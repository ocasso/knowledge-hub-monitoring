# The Knowledge Hub — Monitoring-applicatie (CS3-IN-NCB, Flavor B)

Een gecontaineriseerde monitoring-applicatie met Flask-frontend, Entra ID-login,
backend-API, data-collector en een CI/CD-pipeline. Gebouwd voor Case Study 3.

## Architectuur

```
   Browser
      │ (poort 8000, alleen frontend is extern bereikbaar)
      ▼
 ┌──────────┐    ┌──────────┐    ┌──────────┐
 │ frontend │───▶│   api    │───▶│   db     │
 │ (Flask + │    │ (Flask   │    │ (Postgres│
 │ Entra ID)│    │  JSON)   │    │  +volume)│
 └──────────┘    └──────────┘    └────▲─────┘
                                      │
                                 ┌──────────┐
                                 │collector │  leest host-metrics (psutil)
                                 │          │  + container-metrics (Docker API)
                                 └──────────┘
```

Vier losse containers (REQ-S2P3-003), gekoppeld via twee Docker-netwerken.
Database en API zitten op een intern netwerk; alleen de frontend is extern bereikbaar.

## Snel starten

1. Installeer Docker Desktop.
2. Kopieer het configuratiesjabloon en vul waarden in:
   ```bash
   cp .env.example .env
   # open .env en zet sterke wachtwoorden/keys
   ```
3. Start alles:
   ```bash
   docker compose up --build
   ```
4. Open http://localhost:8000

Zonder Entra ID-waarden draait de app in **dev-modus** (geen login), zodat je
het dashboard direct kunt testen. Vul de `ENTRA_*`-waarden in `.env` om login aan
te zetten (zie Task 2).

## Mock-data (Task 1)

De echte CS1/CS2-databron is niet beschikbaar, dus de collector draait standaard
in **mock-modus** (`DATA_MODE=mock`): hij genereert realistische, schommelende
synthetische metrics. De data ziet er vanzelf levend uit en toont af en toe een
gebeurtenis (piek of container down) — handig voor je Show & Grow-demo.

Stel het gedrag in via `DEMO_SCENARIO` in `.env`:
- `auto` — schommelende basislijn + af en toe vanzelf een event (aanrader voor demo)
- `normal` — rustige, stabiele waarden
- `high_load` — hoge CPU/geheugen (toon een drukke situatie)
- `container_down` — toont een container met status 'exited'

Belangrijk: de mock-provider (`collector/provider.py`) heeft dezelfde interface
als de echte provider. Wil je later echte data? Zet `DATA_MODE=real` en niets
anders verandert — de `RealProvider` leest dan host- en container-stats via de
Docker API.

## Je CS2-code inpluggen

Vervang de inhoud van `collector/collector.py` (of voeg toe) met jouw bestaande
CS2-monitoringscripts. De enige afspraak: schrijf je metingen naar de
`host_metrics`- en `container_metrics`-tabellen, dan verschijnt het automatisch
in het dashboard. Heb je al een API uit CS2? Zet die dan in de `api/`-map.

## Hoe dit project de leeruitkomsten naar Proficient tilt

| LO | Wat in dit project | Bestand |
|----|--------------------|---------|
| LO1 Interoperability | Gecontaineriseerde 3-tier app + IaC via Compose | `docker-compose.yml` |
| LO2 Securing | Entra ID SSO, API-key tussen services, segmentatie, non-root, read-only socket | `frontend/auth.py`, `docker-compose.yml` |
| LO3 Automation | CI/CD die bouwt **en test** + pusht naar registry; config in YAML | `.github/workflows/ci.yml` |
| LO4 Manage & Control | Volume voor data-integriteit, healthchecks, restart-policy, backup-strategie | `docker-compose.yml`, `docs/` |
| LO5 Professional Standard | DOT-onderbouwing in research-document, well-commented code | `docs/` |
| LO6 Personal Leadership | Reflectie op docentfeedback | `docs/` |

## Mapping naar de CS3-taken

- **Task 1** — Flask frontend → `frontend/`
- **Task 2** — Entra ID auth → `frontend/auth.py`
- **Task 3** — Docker + Compose → alle `Dockerfile`s + `docker-compose.yml`
- **Task 4** — CI/CD → `.github/workflows/ci.yml`
- **Task 5** — Container-monitoring → `collector/collector.py`
- **Task 6, 7, 8, 9** — zie de documenten in `docs/`
