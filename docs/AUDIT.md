# Phase 0 — Audit des documents

Date : 2026-12-10
Périmètre : Forest Digital Twin v2 — Parcelle Nord-Rif A1 (forêt du Rif, Maroc)

## 1. Ce qui existe

| Élément | État |
|---|---|
| Cahier des charges POC (CDC Forest digital twin) | Repositionne le projet en démonstrateur scientifique |
| CDC de réalisation (version "6 sprints accomplis") | Décrit le travail de l'équipe précédente comme référence et différenciation |
| Executive Business Plan | Vision produit/SaaS à long terme (horizon différent du PFE) |
| Présentation1.pdf | 3 pages **images uniquement** — texte non extractible, non audité |
| Code existant | **Aucun** — le workspace actuel (`intelligent-missing-data-platform`) est un projet sans rapport. v2 part de zéro |
| Données brutes | **Aucune fournie** — ni polygone de parcelle, ni rasters, ni exports |

## 2. Contradictions et points à vérifier entre documents

1. **Chiffres hérités incohérents** (déjà signalé par le prompt maître) :
   - "8 145 mesures" attribuées tantôt à Sentinel-2 (NDVI), tantôt à Open-Meteo.
   - "1 827 images" Sentinel-2 vs "2 254 séquences de 30 jours" pour le LSTM.
   - "Confiance IA : 81.6%" sans définition — à supprimer ou définir.
   - Règle : tout chiffre sera **recompté depuis les données brutes** avant affichage.

2. **Stack cartographique contradictoire** :
   - CDC réalisation + Business Plan → **Leaflet / React-Leaflet**
   - Prompt maître v2 → **MapLibre GL JS** + React Three Fiber
   - Décision proposée : suivre le prompt maître (MapLibre GL JS), plus moderne et cohérent avec le style "cartographie topographique".

3. **Horizons temporels incompatibles** :
   - CDC réalisation : Période février–août/septembre 2026 (déjà dépassée — on est en décembre 2026).
   - Business Plan : vision SaaS 2-3 ans.
   - Prompt maître : plan de livraison en 8 phases (0-7).
   - Le projet v2 est un **rebuild du démonstrateur** ; le business plan reste un document de vision, pas un cahier des charges technique.

4. **Portée IoT** : les trois documents convergent — capteurs **simulés** (MQTT/Mosquitto), jamais physiques. L'interface doit l'afficher.

5. **Biodiversité** : absente du POC initial, ajoutée comme "axe stratégique" par le CEO dans le CDC de réalisation, puis spécifiée en détail (GBIF/iNaturalist) dans le prompt maître. Confirmée dans le périmètre v2.

6. **LLM** : TinyLlama via Ollama dans le CDC ; le prompt maître exige un modèle **plus fort en français** évalué sur 30 questions, chiffres issus de l'API jamais de la mémoire du modèle.

## 3. Plan proposé (phases du prompt maître)

| Phase | Contenu | Critère d'acceptation |
|---|---|---|
| 0 | Audit, plan, maquettes — **en cours** | Plan validé par l'utilisateur |
| 1 | Socle : design system, auth JWT/RBAC, Docker Compose, CI | `docker compose up` démarre tout |
| 2 | Données réelles (Sentinel-2, Open-Meteo), PostGIS, carte 2D, frise temporelle | Chaque valeur a source + date + nature |
| 3 | Centre de commandement, cycle de vie des alertes | Une alerte traitée de bout en bout |
| 4 | Modèles ML (LSTM vs références, FWI, Isolation Forest, SHAP, MLflow) | Comparaison reproductible |
| 5 | Jumeau 3D (DEM réel), simulateur What-If | Fluide, sync 2D/3D |
| 6 | IoT simulé MQTT, biodiversité GBIF | Données attribuées et étiquetées |
| 7 | Assistant RAG, rapports PDF, mode présentation hors-ligne | Démo 5 min sans erreur |

Priorité si le temps manque : phases 0→4 puis 3D.

## 4. Architecture cible (d'après prompt maître)

- **Frontend** : React + TypeScript + Vite + Tailwind + TanStack Query + Zustand ; MapLibre GL JS (2D) ; Three.js / React Three Fiber (3D) ; i18n FR/AR/EN, RTL-ready
- **Backend** : Flask + SQLAlchemy + Alembic, API REST versionnée + OpenAPI
- **ML** : service séparé (port dédié), MLflow
- **Données** : PostgreSQL + PostGIS, rasters COG
- **Temps réel** : Mosquitto (MQTT) + WebSocket
- **Déploiement** : Docker Compose + GitHub Actions

## 5. Questions bloquantes

Voir la session — les réponses conditionnent la Phase 1.
