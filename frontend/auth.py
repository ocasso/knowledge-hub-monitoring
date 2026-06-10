"""
Entra ID (Azure AD) authenticatie via MSAL - Task 2 van CS3.

Implementeert de OAuth 2.0 / OpenID Connect Authorization Code Flow:
1. Gebruiker gaat naar /login -> wordt naar Microsoft gestuurd.
2. Na inloggen stuurt Microsoft een 'code' terug naar /callback.
3. Wij wisselen die code in voor een token en bewaren de gebruiker in de sessie.

Waarom Entra ID i.p.v. eigen wachtwoorden?
- Centraal identiteitsbeheer (REQ-S2P3-002): één plek voor accounts, MFA en
  Conditional Access. Dit sluit aan op het Zero Trust principe "verify explicitly".
- De applicatie beheert zelf geen wachtwoorden -> kleiner aanvalsoppervlak.

Registreer de app eerst in Entra ID (Azure Portal -> App registrations) en vul
de waarden in via environment variables (.env). Zet de redirect-URI op:
    http://localhost:8000/callback
"""

import os
import msal

CLIENT_ID = os.getenv("ENTRA_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("ENTRA_CLIENT_SECRET", "")
TENANT_ID = os.getenv("ENTRA_TENANT_ID", "")
AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"
REDIRECT_URI = os.getenv("ENTRA_REDIRECT_URI", "http://localhost:8000/callback")
# 'User.Read' is genoeg om te bewijzen wie de gebruiker is.
SCOPE = ["User.Read"]


def _build_msal_app():
    return msal.ConfidentialClientApplication(
        CLIENT_ID, authority=AUTHORITY, client_credential=CLIENT_SECRET
    )


def build_auth_url(state):
    """Bouwt de Microsoft-login-URL waar de gebruiker heen wordt gestuurd."""
    return _build_msal_app().get_authorization_request_url(
        SCOPE, state=state, redirect_uri=REDIRECT_URI
    )


def get_token_from_code(code):
    """Wisselt de teruggekregen 'code' in voor een token + gebruikersinfo."""
    result = _build_msal_app().acquire_token_by_authorization_code(
        code, scopes=SCOPE, redirect_uri=REDIRECT_URI
    )
    return result


def auth_is_configured():
    """Als Entra ID (nog) niet is ingevuld, draaien we in een dev-modus zonder
    login. Zo kun je het dashboard al testen voordat je de app-registratie hebt."""
    return bool(CLIENT_ID and CLIENT_SECRET and TENANT_ID)
