"""
Collector service voor The Knowledge Hub monitoring-applicatie.

Verantwoordelijkheid:
- Haalt periodiek host- en container-metrics op via een DATA PROVIDER.
- De provider is mock (synthetisch) of real (Docker API), zie provider.py.
- Schrijft de metingen weg naar PostgreSQL.

Door de verzameling achter een provider-interface te zetten, kun je zonder
echte infrastructuur ontwikkelen en demonstreren (mock), en later naadloos
overschakelen naar echte data (real) zonder de rest aan te passen.
"""

import os
import time
import logging

import psycopg2

from provider import get_provider

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] collector: %(message)s",
)
log = logging.getLogger(__name__)

DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("DB_NAME", "monitoring")
DB_USER = os.getenv("DB_USER", "monitor")
DB_PASSWORD = os.getenv("DB_PASSWORD", "changeme")
COLLECT_INTERVAL = int(os.getenv("COLLECT_INTERVAL_SECONDS", "15"))
DATA_MODE = os.getenv("DATA_MODE", "mock")


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )


def init_schema(conn):
    """Maakt de tabellen aan als ze nog niet bestaan (idempotent)."""
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS host_metrics (
                id SERIAL PRIMARY KEY,
                ts TIMESTAMPTZ DEFAULT now(),
                cpu_percent REAL,
                memory_percent REAL,
                disk_percent REAL
            );
            CREATE TABLE IF NOT EXISTS container_metrics (
                id SERIAL PRIMARY KEY,
                ts TIMESTAMPTZ DEFAULT now(),
                container_name TEXT,
                cpu_percent REAL,
                memory_mb REAL,
                status TEXT
            );
            """
        )
    conn.commit()
    log.info("Database-schema gecontroleerd/aangemaakt.")


def store_metrics(conn, host, containers):
    """Schrijft alle metingen in een transactie weg (data-integriteit)."""
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO host_metrics (cpu_percent, memory_percent, disk_percent) "
            "VALUES (%s, %s, %s)",
            (host["cpu_percent"], host["memory_percent"], host["disk_percent"]),
        )
        for c in containers:
            cur.execute(
                "INSERT INTO container_metrics (container_name, cpu_percent, memory_mb, status) "
                "VALUES (%s, %s, %s, %s)",
                (c["name"], c["cpu_percent"], c["memory_mb"], c["status"]),
            )
    conn.commit()


def main():
    log.info("Collector start in '%s'-modus. Interval = %ss.", DATA_MODE, COLLECT_INTERVAL)

    conn = None
    for attempt in range(1, 11):
        try:
            conn = get_db_connection()
            break
        except psycopg2.OperationalError:
            log.info("Database nog niet bereikbaar (poging %s/10), wacht 3s...", attempt)
            time.sleep(3)
    if conn is None:
        raise SystemExit("Database niet bereikbaar - collector stopt.")

    init_schema(conn)

    # Kiest mock- of real-provider op basis van DATA_MODE.
    provider = get_provider()

    while True:
        try:
            host = provider.get_host_metrics()
            containers = provider.get_container_metrics()
            store_metrics(conn, host, containers)
            running = sum(1 for c in containers if c["status"] == "running")
            log.info(
                "Opgeslagen: host CPU %.1f%%, %s/%s containers running.",
                host["cpu_percent"], running, len(containers),
            )
        except psycopg2.Error as exc:
            log.error("Database-fout: %s. Verbind opnieuw.", exc)
            try:
                conn = get_db_connection()
            except psycopg2.OperationalError:
                pass
        except Exception as exc:  # noqa: BLE001
            log.error("Onverwachte fout in collect-loop: %s", exc)
        time.sleep(COLLECT_INTERVAL)


if __name__ == "__main__":
    main()
