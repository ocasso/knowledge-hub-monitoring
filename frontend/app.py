"""
Flask web-frontend voor The Knowledge Hub monitoring-applicatie (Task 1).

Toont host- en container-metrics in een dashboard. Toegang is beveiligd met
Entra ID (Task 2): alleen ingelogde gebruikers zien de data.

3-tier architectuur: deze frontend praat NIET met de database, maar haalt
alle data op via de backend-API. Dat houdt de lagen netjes gescheiden.
"""

import os
import uuid
import logging

import requests
from flask import (
    Flask,
    render_template,
    redirect,
    url_for,
    session,
    request,
    jsonify,
    abort,
)

import auth

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] frontend: %(message)s")
log = logging.getLogger(__name__)

app = Flask(__name__)
# SECRET_KEY beveiligt de sessie-cookie. Kom uit env, nooit hardcoden.
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")

# Waar staat de API? In docker-compose is dat de servicenaam 'api'.
API_BASE_URL = os.getenv("API_BASE_URL", "http://api:5000")
API_KEY = os.getenv("API_KEY", "")


def login_required(view):
    """Decorator: stuurt niet-ingelogde gebruikers naar de login-pagina.
    In dev-modus (Entra ID niet geconfigureerd) wordt dit overgeslagen."""
    from functools import wraps

    @wraps(view)
    def wrapped(*args, **kwargs):
        if auth.auth_is_configured() and not session.get("user"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "frontend"})


@app.get("/login")
def login():
    if not auth.auth_is_configured():
        return redirect(url_for("dashboard"))
    # 'state' beschermt tegen CSRF tijdens de OAuth-flow.
    session["state"] = str(uuid.uuid4())
    return redirect(auth.build_auth_url(session["state"]))


@app.get("/callback")
def callback():
    # Controleer de state-waarde (verify explicitly).
    if request.args.get("state") != session.get("state"):
        abort(400, description="State komt niet overeen - mogelijke CSRF.")
    code = request.args.get("code")
    if not code:
        abort(400, description="Geen autorisatiecode ontvangen.")
    result = auth.get_token_from_code(code)
    if "access_token" in result:
        # Bewaar alleen de naam/e-mail in de sessie, niet het token.
        session["user"] = result.get("id_token_claims", {}).get(
            "name", "Onbekende gebruiker"
        )
        log.info("Gebruiker ingelogd: %s", session["user"])
        return redirect(url_for("dashboard"))
    abort(401, description=f"Login mislukt: {result.get('error_description')}")


@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@login_required
def dashboard():
    user = session.get("user", "Dev-modus (geen Entra ID)")
    return render_template("dashboard.html", user=user)


@app.get("/data")
@login_required
def data():
    """Proxy-endpoint: haalt data van de API en geeft het door aan het dashboard.
    Zo blijft de API-key in de frontend-container en niet in de browser."""
    headers = {"X-API-Key": API_KEY} if API_KEY else {}
    try:
        host = requests.get(f"{API_BASE_URL}/api/host/latest", headers=headers, timeout=5).json()
        history = requests.get(f"{API_BASE_URL}/api/host/history?limit=30", headers=headers, timeout=5).json()
        containers = requests.get(f"{API_BASE_URL}/api/containers/latest", headers=headers, timeout=5).json()
    except requests.RequestException as exc:
        log.error("Kon API niet bereiken: %s", exc)
        return jsonify({"error": "API niet bereikbaar"}), 503
    return jsonify({"host": host, "history": history, "containers": containers})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
