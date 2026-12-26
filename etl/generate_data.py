#!/usr/bin/env python3
"""Generate a controlled-scale bank dataset and labeled fraud scenarios."""

from __future__ import annotations

import ipaddress
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv
from faker import Faker

ROOT = Path(__file__).resolve().parents[1]
CLIENT_COUNT = 5_000
TRANSFER_COUNT = 100_000
BATCH_SIZE = 5_000
TRANSFER_COMMIT_SIZE = 1_000
MULE_GROUP_COUNT = 20
MULE_GROUP_SIZE = 6


def database_config() -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "bank_fraud_db"),
        "user": os.getenv("DB_USER", "bank_user"),
        "password": os.getenv("DB_PASSWORD", "bank_password"),
    }


def ensure_empty_database(conn: psycopg.Connection[Any]) -> None:
    tables = (
        "clients",
        "comptes",
        "cartes",
        "appareils",
        "adresses_ip",
        "virements",
        "fraude_ground_truth",
    )
    with conn.cursor() as cur:
        counts = []
        for table in tables:
            cur.execute(f"SELECT count(*) FROM core.{table}")
            counts.append((table, cur.fetchone()[0]))
    populated = [(table, count) for table, count in counts if count]
    if populated:
        details = ", ".join(f"{table}={count}" for table, count in populated)
        raise RuntimeError(
            "La base n'est pas vide; aucune donnée n'a été remplacée "
            f"({details}). Utilisez une base de démonstration vide."
        )


def make_dataset() -> tuple[list[tuple[Any, ...]], ...]:
    rng = random.Random(20261220)
    fake = Faker("fr_FR")
    fake.seed_instance(20261220)
    now = datetime.now(timezone.utc)

    client_ids = [uuid.uuid4() for _ in range(CLIENT_COUNT)]
    account_ids = [uuid.uuid4() for _ in range(CLIENT_COUNT)]
    account_balances = [
        Decimal(rng.randrange(250_000, 5_000_001)).scaleb(-2)
        for _ in range(CLIENT_COUNT)
    ]

    clients = [
        (
            client_ids[i],
            fake.first_name(),
            fake.last_name(),
            f"client{i + 1:05d}@example.test",
            fake.date_of_birth(minimum_age=18, maximum_age=90),
        )
        for i in range(CLIENT_COUNT)
    ]
    accounts = [
        (
            account_ids[i],
            client_ids[i],
            f"AC{i + 1:010d}",
            "EUR",
            account_balances[i],
        )
        for i in range(CLIENT_COUNT)
    ]

    device_by_account: list[uuid.UUID] = [uuid.UUID(int=0)] * CLIENT_COUNT
    ip_by_account: list[tuple[uuid.UUID, str]] = [(uuid.UUID(int=0), "")] * CLIENT_COUNT
    devices: list[tuple[Any, ...]] = []
    addresses: list[tuple[Any, ...]] = []
    next_device_index = 0
    next_ip_index = 1
    base_ip = int(ipaddress.IPv4Address("10.0.0.1"))

    for group in range(MULE_GROUP_COUNT):
        indexes = range(group * MULE_GROUP_SIZE, (group + 1) * MULE_GROUP_SIZE)
        device_id = uuid.uuid4()
        ip_id = uuid.uuid4()
        ip_text = str(ipaddress.IPv4Address(base_ip + next_ip_index))
        next_device_index += 1
        next_ip_index += 1
        devices.append((device_id, f"shared-device-{group + 1:03d}"))
        addresses.append((ip_id, ip_text))
        for index in indexes:
            device_by_account[index] = device_id
            ip_by_account[index] = (ip_id, ip_text)

    for index in range(MULE_GROUP_COUNT * MULE_GROUP_SIZE, CLIENT_COUNT):
        device_id = uuid.uuid4()
        ip_id = uuid.uuid4()
        ip_text = str(ipaddress.IPv4Address(base_ip + next_ip_index))
        next_device_index += 1
        next_ip_index += 1
        devices.append((device_id, f"device-{next_device_index:05d}-{uuid.uuid4().hex[:12]}"))
        addresses.append((ip_id, ip_text))
        device_by_account[index] = device_id
        ip_by_account[index] = (ip_id, ip_text)

    cards = [
        (
            uuid.uuid4(),
            account_ids[i],
            f"{rng.randrange(10_000):04d}",
            rng.choice(("Visa", "Mastercard")),
            (now.date() + timedelta(days=rng.randint(365, 1_825))),
        )
        for i in range(CLIENT_COUNT)
    ]

    calls: list[tuple[Any, ...]] = []
    timestamp_updates: list[tuple[str, datetime]] = []
    reference_by_tx_id: dict[uuid.UUID, str] = {}
    truth: list[tuple[Any, ...]] = []

    def add_transfer(
        source_index: int,
        destination_index: int,
        amount: Decimal,
        ts: datetime,
        scenario: str | None = None,
    ) -> uuid.UUID:
        if source_index == destination_index:
            raise ValueError("Un virement ne peut pas cibler le même compte.")
        if amount <= 0 or account_balances[source_index] < amount:
            raise ValueError("Montant invalide ou solde insuffisant pendant la génération.")
        account_balances[source_index] -= amount
        account_balances[destination_index] += amount
        tx_id = uuid.uuid4()
        reference = f"demo-{tx_id.hex}"
        _, ip_text = ip_by_account[source_index]
        reference_by_tx_id[tx_id] = reference
        calls.append(
            (
                account_ids[source_index],
                account_ids[destination_index],
                amount,
                device_by_account[source_index],
                ip_text,
                reference,
            )
        )
        timestamp_updates.append((reference, ts))
        if scenario:
            truth.append((uuid.uuid4(), scenario, "virement", tx_id))
        return tx_id

    for _ in range(25):
        length = rng.randint(3, 6)
        ring = rng.sample(range(CLIENT_COUNT), length)
        start = now - timedelta(days=rng.randint(0, 60), minutes=rng.randint(0, 1_440))

        elapsed = 0
        for offset, source in enumerate(ring):
            destination = ring[(offset + 1) % length]
            amount = Decimal(rng.randint(500, 7_500)).scaleb(-2)

            add_transfer(
                source,
                destination,
                amount,
                start + timedelta(seconds=elapsed),
                "cycle_blanchiment",
            )

            elapsed += rng.randint(2, 8)

    for _ in range(50):
        hop_count = rng.randint(3, 5)
        chain = rng.sample(range(CLIENT_COUNT), hop_count + 1)
        start = now - timedelta(days=rng.randint(0, 60), minutes=rng.randint(0, 1_440))
        elapsed = 0
        for source, destination in zip(chain, chain[1:]):
            elapsed += rng.randint(2, 15)
            amount = Decimal(rng.randint(300, 6_000)).scaleb(-2)
            add_transfer(
                source,
                destination,
                amount,
                start + timedelta(seconds=elapsed),
                "chaine_rapide",
            )

    while len(calls) < TRANSFER_COUNT:
        source = rng.randrange(CLIENT_COUNT)
        if account_balances[source] < Decimal("2.00"):
            continue
        destination = rng.randrange(CLIENT_COUNT - 1)
        if destination >= source:
            destination += 1
        amount = min(
            Decimal(rng.randint(100, 12_000)).scaleb(-2),
            account_balances[source] - Decimal("0.01"),
        ).quantize(Decimal("0.01"))
        if amount <= 0:
            continue
        ts = now - timedelta(
            seconds=rng.randint(0, 90 * 24 * 60 * 60),
            microseconds=rng.randint(0, 999_999),
        )
        add_transfer(source, destination, amount, ts)

    mule_indexes = range(MULE_GROUP_COUNT * MULE_GROUP_SIZE)
    truth.extend(
        (uuid.uuid4(), "mules_appareil_ip", "compte", account_ids[index])
        for index in mule_indexes
    )

    if len(calls) != TRANSFER_COUNT:
        raise AssertionError(f"Nombre de virements inattendu: {len(calls)}")
    final_accounts = [
        (account_balances[i], account_ids[i]) for i in range(CLIENT_COUNT)
    ]
    return (
        clients,
        accounts,
        cards,
        devices,
        addresses,
        calls,
        timestamp_updates,
        reference_by_tx_id,
        truth,
        final_accounts,
    )


def insert_batched(
    conn: psycopg.Connection[Any],
    statement: str,
    rows: list[tuple[Any, ...]],
) -> None:
    with conn.cursor() as cur:
        for start in range(0, len(rows), BATCH_SIZE):
            cur.executemany(statement, rows[start : start + BATCH_SIZE])


def main() -> int:
    dataset = make_dataset()
    (
        clients,
        accounts,
        cards,
        devices,
        addresses,
        calls,
        timestamp_updates,
        reference_by_tx_id,
        truth,
        expected_accounts,
    ) = dataset

    try:
        with psycopg.connect(**database_config()) as conn:
            ensure_empty_database(conn)
            conn.commit()
            with conn.transaction():
                insert_batched(
                    conn,
                    "INSERT INTO core.clients (id, prenom, nom, email, date_naissance) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    clients,
                )
                insert_batched(
                    conn,
                    "INSERT INTO core.comptes (id, client_id, numero_compte, devise, solde) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    accounts,
                )
                insert_batched(
                    conn,
                    "INSERT INTO core.cartes (id, compte_id, quatre_derniers, reseau, expire_le) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    cards,
                )
                insert_batched(
                    conn,
                    "INSERT INTO core.appareils (id, empreinte) VALUES (%s, %s)",
                    devices,
                )
                insert_batched(
                    conn,
                    "INSERT INTO core.adresses_ip (id, adresse) VALUES (%s, %s::inet)",
                    addresses,
                )

            call_sql = "SELECT core.sp_effectuer_virement(%s, %s, %s, %s, %s::inet, %s)"
            for start in range(0, len(calls), TRANSFER_COMMIT_SIZE):
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.executemany(
                            call_sql,
                            calls[start : start + TRANSFER_COMMIT_SIZE],
                        )

            with conn.transaction():
                with conn.cursor() as cur:
                    for start in range(0, len(timestamp_updates), BATCH_SIZE):
                        batch = timestamp_updates[start : start + BATCH_SIZE]
                        references = [row[0] for row in batch]
                        timestamps = [row[1] for row in batch]
                        cur.execute(
                            """
                            UPDATE core.virements AS v
                            SET ts = patch.ts
                            FROM unnest(%s::text[], %s::timestamptz[]) AS patch(ref, ts)
                            WHERE v.reference_txn = patch.ref
                            """,
                            (references, timestamps),
                        )

                    references = [call[-1] for call in calls]
                    cur.execute(
                        """
                        SELECT id, reference_txn
                        FROM core.virements
                        WHERE reference_txn = ANY(%s)
                        """,
                        (references,),
                    )
                    actual_ids_by_reference = {
                        reference: tx_id for tx_id, reference in cur.fetchall()
                    }
                    if len(actual_ids_by_reference) != TRANSFER_COUNT:
                        raise RuntimeError(
                            "Le nombre d'identifiants de virements retournés par PostgreSQL "
                            "ne correspond pas au nombre généré."
                        )

                    truth = [
                        (
                            truth_id,
                            scenario,
                            target_type,
                            actual_ids_by_reference[
                                reference_by_tx_id[target_id]
                            ]
                            if target_type == "virement"
                            else target_id,
                        )
                        for truth_id, scenario, target_type, target_id in truth
                    ]
                insert_batched(
                    conn,
                    "INSERT INTO core.fraude_ground_truth (id, scenario, cible_type, cible_id) "
                    "VALUES (%s, %s, %s, %s)",
                    truth,
                )

            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM core.virements")
                transfer_count = cur.fetchone()[0]
                cur.execute(
                    "SELECT scenario, count(*) FROM core.fraude_ground_truth "
                    "GROUP BY scenario ORDER BY scenario"
                )
                truth_counts = cur.fetchall()
                cur.execute("SELECT sum(solde) FROM core.comptes")
                total_balance = cur.fetchone()[0]

        expected_total = sum((row[0] for row in expected_accounts), Decimal("0.00"))
        if total_balance != expected_total:
            raise RuntimeError(
                f"Conservation des soldes invalide: attendu {expected_total}, obtenu {total_balance}"
            )

        print("Génération terminée.")
        print(f"Clients et comptes : {CLIENT_COUNT:,}")
        print(f"Virements : {transfer_count:,}")
        print(f"Appareils : {len(devices):,} | Adresses IP : {len(addresses):,}")
        print(f"Solde total : {total_balance:.2f} EUR (conservé)")
        print("Vérité terrain :")
        for scenario, count in truth_counts:
            print(f"  {scenario}: {count:,}")
        return 0
    except Exception as exc:
        print(f"Échec de la génération: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
