#!/usr/bin/env python3
"""Idempotently synchronize the PostgreSQL fraud model into Neo4j."""

from __future__ import annotations

import os
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parents[1]
BATCH_SIZE = 5_000


def to_neo4j_utc(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    return value


def env_config() -> tuple[dict[str, Any], dict[str, str]]:
    load_dotenv(ROOT / ".env")
    pg = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "bank_fraud_db"),
        "user": os.getenv("DB_USER", "bank_user"),
        "password": os.getenv("DB_PASSWORD", "bank_password"),
    }
    neo = {
        "uri": os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        "user": os.getenv("NEO4J_USER", "neo4j"),
        "password": os.getenv("NEO4J_PASSWORD", "bank_password"),
        "database": os.getenv("NEO4J_DATABASE", "neo4j"),
    }
    return pg, neo


def create_constraints(driver: Any, database: str) -> None:
    statements = (
        "CREATE CONSTRAINT client_id IF NOT EXISTS FOR (n:Client) REQUIRE n.id IS UNIQUE",
        "CREATE CONSTRAINT compte_id IF NOT EXISTS FOR (n:Compte) REQUIRE n.id IS UNIQUE",
        "CREATE CONSTRAINT appareil_id IF NOT EXISTS FOR (n:Appareil) REQUIRE n.id IS UNIQUE",
        "CREATE CONSTRAINT ip_id IF NOT EXISTS FOR (n:IP) REQUIRE n.id IS UNIQUE",
    )
    with driver.session(database=database) as session:
        for statement in statements:
            session.run(statement).consume()


def write_batches(
    pg_conn: psycopg.Connection[Any],
    driver: Any,
    database: str,
    select_sql: str,
    cypher: str,
    transform: Any = None,
) -> int:
    total = 0
    with pg_conn.cursor() as cursor:
        cursor.execute(select_sql)
        with driver.session(database=database) as session:
            while rows := cursor.fetchmany(BATCH_SIZE):
                records = [
                    {key: to_neo4j_utc(value) for key, value in dict(row).items()}
                    for row in rows
                ]
                if transform:
                    records = [transform(record) for record in records]
                session.run(cypher, rows=records).consume()
                total += len(records)
    return total


def main() -> int:
    pg_config, neo_config = env_config()
    driver = None
    try:
        driver = GraphDatabase.driver(
            neo_config["uri"],
            auth=(neo_config["user"], neo_config["password"]),
        )
        driver.verify_connectivity()
        create_constraints(driver, neo_config["database"])

        totals: dict[str, int] = {}
        with psycopg.connect(**pg_config, row_factory=psycopg.rows.dict_row) as pg_conn:
            pg_conn.execute("SET TIME ZONE 'UTC'")
            row = pg_conn.execute("SELECT current_setting('TimeZone') AS tz").fetchone()
            timezone_name = row["tz"] if row else None
            if timezone_name != "UTC":
                raise RuntimeError(f"Fuseau PostgreSQL inattendu: {timezone_name}")

            totals["clients"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                "SELECT id::text AS id, prenom, nom, email FROM core.clients ORDER BY id",
                """
                UNWIND $rows AS row
                MERGE (n:Client {id: row.id})
                SET n.prenom = row.prenom, n.nom = row.nom, n.email = row.email
                """,
            )
            totals["comptes"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                """
                SELECT id::text AS id, client_id::text AS client_id, numero_compte,
                       devise, solde::float8 AS solde
                FROM core.comptes ORDER BY id
                """,
                """
                UNWIND $rows AS row
                MERGE (n:Compte {id: row.id})
                SET n.numero_compte = row.numero_compte,
                    n.devise = row.devise, n.solde = row.solde
                """,
            )
            totals["appareils"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                "SELECT id::text AS id, empreinte FROM core.appareils ORDER BY id",
                """
                UNWIND $rows AS row
                MERGE (n:Appareil {id: row.id})
                SET n.empreinte = row.empreinte
                """,
            )
            totals["ips"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                "SELECT id::text AS id, adresse::text AS adresse FROM core.adresses_ip ORDER BY id",
                """
                UNWIND $rows AS row
                MERGE (n:IP {id: row.id})
                SET n.adresse = row.adresse
                """,
            )
            totals["possede"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                """
                SELECT client_id::text AS client_id, id::text AS account_id
                FROM core.comptes ORDER BY id
                """,
                """
                UNWIND $rows AS row
                MATCH (c:Client {id: row.client_id})
                MATCH (a:Compte {id: row.account_id})
                MERGE (c)-[:POSSEDE]->(a)
                """,
            )
            totals["virements"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                """
                SELECT id::text AS tx_id, compte_source::text AS source_id,
                       compte_destination::text AS destination_id, montant::float8 AS montant,
                       ts, reference_txn AS ref
                FROM core.virements ORDER BY ts, id
                """,
                """
                UNWIND $rows AS row
                MATCH (s:Compte {id: row.source_id})
                MATCH (d:Compte {id: row.destination_id})
                MERGE (s)-[r:VIRE {tx_id: row.tx_id}]->(d)
                SET r.montant = row.montant, r.ts = row.ts, r.ref = row.ref
                """,
            )
            totals["appareils_utilises"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                """
                SELECT DISTINCT compte_source::text AS account_id, appareil_id::text AS device_id
                FROM core.virements ORDER BY account_id, device_id
                """,
                """
                UNWIND $rows AS row
                MATCH (a:Compte {id: row.account_id})
                MATCH (d:Appareil {id: row.device_id})
                MERGE (a)-[:UTILISE_APPAREIL]->(d)
                """,
            )
            totals["ips_utilisees"] = write_batches(
                pg_conn,
                driver,
                neo_config["database"],
                """
                SELECT DISTINCT v.compte_source::text AS account_id, ip.id::text AS ip_id
                FROM core.virements v
                JOIN core.adresses_ip ip ON ip.adresse = v.ip
                ORDER BY account_id, ip_id
                """,
                """
                UNWIND $rows AS row
                MATCH (a:Compte {id: row.account_id})
                MATCH (i:IP {id: row.ip_id})
                MERGE (a)-[:UTILISE_IP]->(i)
                """,
            )

        print("Synchronisation Neo4j terminée (MERGE idempotent).")
        for entity, count in totals.items():
            print(f"  {entity}: {count:,}")
        return 0
    except Exception as exc:
        traceback.print_exc()
        print(f"Échec de la synchronisation PostgreSQL → Neo4j: {exc}", file=sys.stderr)
        return 1
    finally:
        if driver is not None:
            driver.close()


if __name__ == "__main__":
    raise SystemExit(main())