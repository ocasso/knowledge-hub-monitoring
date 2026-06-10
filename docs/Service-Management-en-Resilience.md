# Service Management & Resilience — The Knowledge Hub (CS3, Task 8)

Dit document beschrijft hoe de gecontaineriseerde monitoring-applicatie en de
CI/CD-pipeline beheerd worden, en hoe we data en service herstellen bij uitval.
Het dekt REQ-S2P3-012 (resilience & data-integriteit) en REQ-S2P3-013
(operationeel beheer).

> Vul de cursieve stukken aan met je eigen keuzes en bewijs (screenshots,
> logfragmenten). De assessor wil zien dat jij de afwegingen begrijpt.

## 1. ITIL-beheerprocessen voor de nieuwe omgeving

### Incident Management
Een incident is een ongeplande onderbreking (bijv. de frontend-container is
gecrasht). Detectie verloopt via het dashboard zelf en via de container-status
in het overzicht. De `restart: unless-stopped`-policy in `docker-compose.yml`
herstart een gecrashte container automatisch — eerstelijns-herstel zonder
handmatig ingrijpen.

- *Voorbeeld-incident: API niet bereikbaar → frontend toont "API niet bereikbaar".*
- *Eerste actie: `docker compose logs api` bekijken.*

### Problem Management
Waar incident management symptomen oplost, zoekt problem management de
onderliggende oorzaak. Een container die telkens herstart wijst op een
structureel probleem (bijv. verkeerde database-credentials). De gestructureerde
logging in elke service helpt de root cause te vinden.

### Change Management
Elke wijziging gaat via Git en de CI/CD-pipeline. Wijzigingen worden eerst op
een feature-branch getest (de pipeline draait de tests), daarna gemerged naar
`main`, waarna de images automatisch worden gebouwd. Zo is elke change
traceerbaar, getest en terug te draaien (`git revert`).

## 2. Backup- en restore-strategie

### Wat moet er gebackupt worden?
| Onderdeel | Waar | Strategie |
|-----------|------|-----------|
| Monitoring-data | Postgres in volume `monitoring-data` | Periodieke `pg_dump` |
| Configuratie | `.env`, `docker-compose.yml` | In version control (behalve secrets) |
| Container-images | Container registry (GHCR) | Getagd per commit-SHA |

### RPO en RTO
- **RPO (max. dataverlies):** *bijv. 1 uur* — bepaalt hoe vaak je een backup draait.
- **RTO (max. hersteltijd):** *bijv. 30 minuten* — bepaalt hoe snel je weer draait.

### Backup maken (voorbeeld)
```bash
# Dump de database naar een bestand met datum in de naam.
docker compose exec db pg_dump -U monitor monitoring > backup_$(date +%F).sql
```

### Restore uitvoeren (voorbeeld)
```bash
# Zet een backup terug in een schone database.
cat backup_2026-06-10.sql | docker compose exec -T db psql -U monitor -d monitoring
```

Omdat de images per commit-SHA getagd zijn, kun je de hele applicatie naar een
exacte eerdere versie terugzetten door die tag te deployen.

## 3. Reflectie-haakje voor LO4
Beschrijf hier kort waarom containerisatie het beheer makkelijker maakt dan de
oude situatie (één script op één VM): reproduceerbaarheid, isolatie, en
automatisch herstel via de restart-policy.
