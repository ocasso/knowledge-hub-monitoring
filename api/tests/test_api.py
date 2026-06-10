"""
Basis-tests voor de API.

Waarom tests in de pipeline?
De rubriek voor LO3 (Proficient) vraagt om een CI/CD pipeline die images
'builds AND tests'. Deze test draait automatisch in GitHub Actions vóór de
build, zodat kapotte code niet wordt gepubliceerd.
"""

import sys
import os

# Zorg dat app.py importeerbaar is vanuit de tests-map.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import app  # noqa: E402


def test_health_returns_ok():
    """Het /health-endpoint moet bereikbaar zijn zonder database."""
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "api"


def test_unknown_route_returns_404():
    client = app.test_client()
    response = client.get("/bestaat-niet")
    assert response.status_code == 404
