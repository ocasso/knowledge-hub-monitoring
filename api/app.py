"""
Backend API voor The Knowledge Hub monitoring-applicatie.

Verantwoordelijkheid:
- Leest metrics uit PostgreSQL en stelt ze beschikbaar als JSON.
- Dit is de API-laag in een 3-tier architectuur (frontend -> API -> database).

Waarom een aparte API tussen frontend en database?
- De frontend hoeft de database niet rechtstreeks te kennen (loose coupling).
- Je kunt later andere clients (mobiel, andere dashboards) op dezelfde API zetten.
- Beveiliging: alleen de API praat met de database; de frontend heeft geen db-credentials.
"""

import os
import logging

import psycopg2
import psycopg2.extras
from flask import Flask, jsonify, request, abort

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] api: %(message)s")
log = logging.getLogger(__name__)

app = Flask(__name__)

# Configuratie via environment variables (REQ-S2P3-010).
DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("DB_NAME", "monitoring")
DB_USER = os.getenv("DB_USER", "monitor")
DB_PASSWORD = os.getenv("DB_PASSWORD", "changeme")

# Eenvoudige API-key bescherming. De frontend stuurt deze mee in een header.
# Dit illustreert het Zero Trust principe "verify explicitly" tussen services.
API_KEY = os.getenv("API_KEY", "")


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD,
        cursor_factory=psycopg2.extras.RealDictCursor,
    )


def require_api_key():
    """Controleert de API-key indien geconfigureerd. Service-to-service auth."""
    if API_KEY and request.headers.get("X-API-Key") != API_KEY:
        abort(401, description="Ongeldige of ontbrekende API-key.")


@app.get("/health")
def health():
    """Healthcheck-endpoint. Bewust GEEN database-afhankelijkheid, zodat
    de container als 'gezond' geldt zodra het proces draait. Wordt gebruikt
    door de healthcheck in docker-compose."""
    return jsonify({"status": "ok", "service": "api"})


@app.get("/api/host/latest")
def host_latest():
    require_api_key()
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM host_metrics ORDER BY ts DESC LIMIT 1")
        row = cur.fetchone()
    return jsonify(row or {})


@app.get("/api/host/history")
def host_history():
    require_api_key()
    limit = min(int(request.args.get("limit", 50)), 500)
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM host_metrics ORDER BY ts DESC LIMIT %s", (limit,))
        rows = cur.fetchall()
    return jsonify(list(reversed(rows)))


@app.get("/api/containers/latest")
def containers_latest():
    """Laatste meting per container. Voor het container-overzicht (Task 5)."""
    require_api_key()
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (container_name)
                container_name, cpu_percent, memory_mb, status, ts
            FROM container_metrics
            ORDER BY container_name, ts DESC
            """
        )
        rows = cur.fetchall()
    return jsonify(list(rows))


if __name__ == "__main__":
    # In productie draait gunicorn (zie Dockerfile); dit is voor lokaal debuggen.
    app.run(host="0.0.0.0", port=5000)
