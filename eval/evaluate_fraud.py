
#!/usr/bin/env python3
"""Run Cypher fraud detectors and evaluate them against PostgreSQL labels."""

from __future__ import annotations

import json
import os
import re
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv
from neo4j import READ_ACCESS, GraphDatabase

ROOT = Path(__file__).resolve().parents[1]
QUERY_FILE = ROOT / "cypher" / "fraud_queries.cypher"
PATH_LIMIT = 5_000
TX_TIMEOUT_SEC = 120.0


def configs() -> tuple[dict[str, Any], dict[str, str]]:
    load_dotenv(ROOT / ".env")
    pg = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5433")),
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


def load_queries() -> dict[str, str]:
    text = QUERY_FILE.read_text(encoding="utf-8")
    matches = list(re.finditer(r"(?m)^// query: ([a-z_]+)\s*$", text))
    queries: dict[str, str] = {}

    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        query = text[match.end():end]
        query = "\n".join(
            line for line in query.splitlines()
            if not line.lstrip().startswith("//")
        )
        query = query.strip().rstrip(";")

        if not query:
            raise ValueError(f"Requête Cypher vide: {match.group(1)}")

        queries[match.group(1)] = query

    expected = {
        "cycle_blanchiment",
        "mules_appareil_ip",
        "chaine_rapide",
    }

    if set(queries) != expected:
        raise ValueError(
            f"Requêtes attendues {sorted(expected)}, reçues {sorted(queries)}"
        )

    return queries


def load_truth(
    conn: psycopg.Connection[Any],
) -> dict[str, set[tuple[str, str]]]:

    with conn.cursor() as cur:
        cur.execute(
            "SELECT scenario, cible_type, cible_id::text "
            "FROM core.fraude_ground_truth"
        )

        truth: dict[str, set[tuple[str, str]]] = {}

        for scenario, target_type, target_id in cur.fetchall():
            truth.setdefault(scenario, set()).add(
                (target_type, target_id)
            )

    return truth


def _read_detector_rows(
    tx: Any,
    scenario: str,
    query: str,
    params: dict[str, Any],
) -> set[tuple[str, str]]:

    found: set[tuple[str, str]] = set()
    result = tx.run(query, **params)

    for record in result:
        if scenario == "mules_appareil_ip":
            found.update(
                ("compte", value)
                for value in record["account_ids"]
            )
        else:
            found.update(
                ("virement", value)
                for value in record["tx_ids"]
            )

    result.consume()
    return found


def run_detector(
    session: Any,
    scenario: str,
    query: str,
    since: datetime,
    until: datetime,
    timeout_sec: float,
    json_mode: bool = False,
) -> tuple[set[tuple[str, str]], float]:

    params: dict[str, Any] = {
        "path_limit": PATH_LIMIT,
        "limit": PATH_LIMIT,
    }

    if scenario in ("cycle_blanchiment", "chaine_rapide"):
        params.update(since=since, until=until)

    if scenario == "chaine_rapide":
        params["max_gap_seconds"] = 30

    start = time.perf_counter()

    print(
        f"[eval] début {scenario} (timeout={timeout_sec:.0f}s)...",
        flush=True,
        file=sys.stderr if json_mode else sys.stdout,
    )

    with session.begin_transaction(timeout=timeout_sec) as tx:
        found = _read_detector_rows(tx, scenario, query, params)
        tx.commit()

    elapsed = time.perf_counter() - start

    print(
        f"[eval] fin   {scenario} en {elapsed:.2f}s ({len(found)} cibles)",
        flush=True,
        file=sys.stderr if json_mode else sys.stdout,
    )

    return found, elapsed


def main(json_mode: bool = False) -> int:

    driver = None

    try:
        pg_config, neo_config = configs()
        queries = load_queries()

        with psycopg.connect(**pg_config) as pg_conn:
            truth = load_truth(pg_conn)

        missing_scenarios = set(queries) - set(truth)

        if missing_scenarios:
            raise RuntimeError(
                "Vérité terrain absente pour: "
                + ", ".join(sorted(missing_scenarios))
            )

        driver = GraphDatabase.driver(
            neo_config["uri"],
            auth=(neo_config["user"], neo_config["password"]),
        )

        driver.verify_connectivity()

        until = datetime.now(timezone.utc) + timedelta(minutes=1)
        since = until - timedelta(days=180)

        detected: dict[str, set[tuple[str, str]]] = {}
        times: dict[str, float] = {}

        with driver.session(
            database=neo_config["database"],
            default_access_mode=READ_ACCESS,
        ) as session:

            for scenario, query in queries.items():
                found, elapsed = run_detector(
                    session,
                    scenario,
                    query,
                    since,
                    until,
                    TX_TIMEOUT_SEC,
                    json_mode,
                )

                detected[scenario] = found
                times[scenario] = elapsed

        total_true = 0
        total_found = 0
        total_tp = 0

        metrics: dict[str, dict[str, Any]] = {}

        for scenario in sorted(queries):
            expected = truth.get(scenario, set())
            actual = detected[scenario]
            true_positives = expected & actual

            recall = (
                len(true_positives) / len(expected)
                if expected else 0.0
            )

            precision = (
                len(true_positives) / len(actual)
                if actual else 0.0
            )

            total_true += len(expected)
            total_found += len(actual)
            total_tp += len(true_positives)

            metrics[scenario] = {
                "rappel": round(recall * 100, 2),
                "precision": round(precision * 100, 2),
                "tp": len(true_positives),
                "detected": len(actual),
                "truth": len(expected),
                "time_seconds": round(times[scenario], 2),
            }

        overall_recall = (
            total_tp / total_true if total_true else 0.0
        )

        overall_precision = (
            total_tp / total_found if total_found else 0.0
        )

        metrics["GLOBAL"] = {
            "rappel": round(overall_recall * 100, 2),
            "precision": round(overall_precision * 100, 2),
            "tp": total_tp,
            "detected": total_found,
            "truth": total_true,
            "time_seconds": round(sum(times.values()), 2),
        }

        if json_mode:
            result = {
                "success": True,
                "window_days": 180,
                "times": times,
                "metrics": metrics,
            }

            print(json.dumps(result, ensure_ascii=False))
        else:
            print("\nÉvaluation des détecteurs (fenêtre temporelle : 180 jours)")

            for scenario in sorted(queries):
                item = metrics[scenario]

                print(
                    f"{scenario:20s} "
                    f"rappel={item['rappel']:6.2f}% "
                    f"précision={item['precision']:6.2f}% "
                    f"(TP={item['tp']}, "
                    f"détectés={item['detected']}, "
                    f"vérité={item['truth']})"
                )

            item = metrics["GLOBAL"]

            print(
                f"{'GLOBAL':20s} "
                f"rappel={item['rappel']:6.2f}% "
                f"précision={item['precision']:6.2f}% "
                f"(TP={item['tp']}, "
                f"détectés={item['detected']}, "
                f"vérité={item['truth']})"
            )

        return 0

    except Exception as exc:

        if json_mode:
            print(
                json.dumps({
                    "success": False,
                    "error": str(exc),
                }, ensure_ascii=False)
            )
        else:
            traceback.print_exc()
            print(
                f"Échec de l'évaluation: {exc}",
                file=sys.stderr,
            )

        return 1

    finally:
        if driver is not None:
            driver.close()


if __name__ == "__main__":
    json_mode = "--json" in sys.argv
    raise SystemExit(main(json_mode))
