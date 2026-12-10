# Forest Digital Twin v2

Jumeau numérique de la **Parcelle Nord-Rif A1** (forêt du Rif, Maroc) — démonstrateur scientifique (PFE Master 2).

Objectif : en moins de 2 minutes, répondre à *où est le risque, pourquoi, comment il va évoluer, que faire*.

## Démarrage rapide

```bash
cp .env.example .env          # adapter les secrets
docker compose up --build     # une seule commande
docker compose exec backend python -m app.seed   # comptes démo
```

| Service    | URL                        |
|------------|----------------------------|
| Frontend   | http://localhost:5173      |
| Backend    | http://localhost:5000      |
| API ML     | http://localhost:5001      |
| PostGIS    | localhost:5432             |
| MQTT       | localhost:1883 / 9001 (WS) |

Comptes démo : `admin@forest.local` / `agent@forest.local` / `researcher@forest.local` (mot de passe dans `backend/app/seed.py`).

## Architecture

```
frontend/    React 18 + TS + Vite + Tailwind 4 + MapLibre GL + TanStack Query + Zustand
backend/     Flask + SQLAlchemy + Alembic + JWT/RBAC + PostGIS
ml-service/  Flask (LSTM, FWI, Isolation Forest, SHAP — phases 4+)
docs/        CDC, audit, ADR, maquettes
deploy/      nginx, mosquitto
```

## Règles non négociables

- Aucune donnée inventée : chaque valeur affiche **source, date, nature** (observée / interpolée / prédite / simulée).
- Capteurs IoT **simulés** — l'interface le dit.
- Chiffres hérités recomptés depuis les données brutes (voir `docs/AUDIT.md`).
- Code et commits en anglais ; interface FR/EN/AR (RTL-ready) via i18n.

## Plan de livraison

Voir `docs/AUDIT.md` et le prompt maître — phases 0 à 7.
