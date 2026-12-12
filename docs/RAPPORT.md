# Forest Digital Twin v2 — Rapport technique

**Parcelle Nord-Rif A1 (Rif, Maroc)** · Projet PFE — Master
*Document de soumission — Décembre 2026*

---

## 1. Résumé exécutif

Forest Digital Twin v2 est un jumeau numérique complet de la parcelle forestière
Nord-Rif A1. Contrairement aux itérations précédentes (POC avec données simulées),
ce projet repose sur des **données réelles et traçables** : imagerie Sentinel-2 L2A,
archives météo Open-Meteo, occurrences biodiversité GBIF — chaque valeur stockée
en base porte sa source, sa date et sa nature (observée / interpolée / prédite /
simulée). Aucun chiffre n'est inventé.

Le système couvre l'ensemble du cycle : ingestion → base PostGIS → scoring →
alertes → modèles ML explicables → visualisation 2D/3D → IoT → assistant →
rapport PDF.

## 2. Architecture

```
┌─────────────┐   ┌──────────────┐   ┌─────────────────┐
│  Frontend   │   │   Backend    │   │   ml-service    │
│ React/TS    │──▶│ Flask+JWT    │──▶│ XGBoost/LSTM/   │
│ Vite/Tailwind│  │ SQLAlchemy   │   │ SHAP/MLflow/FWI │
│ MapLibre+3D │   │ PostGIS+RBAC │   └────────┬────────┘
└─────────────┘   └──────┬───────┘            │
                         │                    │
              ┌──────────▼──────────┐  ┌──────▼──────┐
              │   PostgreSQL/PostGIS│  │  file://MLflow│
              │   + Mosquitto (MQTT)│  └─────────────┘
              └─────────────────────┘
```

| Composant | Technologie | Rôle |
|---|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind, MapLibre GL, Three.js | 8 écrans métier |
| Backend | Flask, SQLAlchemy, GeoAlchemy2, JWT, RBAC, Rate-limit | API REST `/api/v1` |
| ML service | XGBoost, TensorFlow (LSTM), SHAP, MLflow, cffdrs-fire | Prévision NDVI, FWI, anomalies |
| Données | PostGIS (PostgreSQL 15), Mosquitto MQTT | Stockage + IoT |
| Déploiement | Docker Compose, GitHub Actions CI | Reproductible |

## 3. Données — tout est sourcé

| Source | Contenu | Volume | Nature |
|---|---|---|---|
| **Sentinel-2 L2A** (Microsoft Planetary Computer STAC) | NDVI, NBR, NDMI par maille (31 zones), scène mensuelle 2023→2026 | 3 408 lignes | **observée** |
| **Open-Meteo Archive** | temp, humidité, vent, pluie 2020→2026 | 10 108 lignes | **observée** |
| **GBIF.org** | occurrences faune/flore dans l'emprise | 1 500 observations | **observée** |
| **Capteurs IoT** | 12 capteurs (T°, humidité, sol, fumée) via MQTT | en continu | **simulée** — étiquetée partout |
| **Scoring/alertes** | santé, risque feu/sécheresse | 31 zones | dérivée des observées |

Règle d'or implémentée : chaque ligne `zone_metrics` porte `source`, `metric_date`,
`nature` et `quality` (ex. nébulosité). L'UI affiche la provenance sur chaque
popup et chaque graphique.

## 4. Parcelle et maillage

- Emprise approximative documentée : bbox `(-5.36, 35.18) → (-5.24, 35.26)`,
  centre `(-5.30, 35.22)` — signalée dans l'interface.
- Grille régulière **M01–M30** + zone englobante **PARCELLE**, découpées par
  PostGIS (`ST_Intersection`), ~22 ha au total.
- La météo est stockée une fois sur PARCELLE (valeur uniforme documentée)
  pour éviter 300k lignes redondantes — répliquée côté ML.

## 5. Modèles ML — évaluation honnête

**Protocole** : split chronologique 70/15/15 (train/val/test), aucun shuffle,
scalers sur train uniquement, métriques calculées **uniquement sur les dates
où le NDVI a été réellement observé** (scènes Sentinel-2) — les jours
interpolés ne gonflent pas les scores.

| Modèle | Rôle | Résultat (ex. zone M02) |
|---|---|---|
| Persistance | Référence naïve J+1..J+7 | RMSE ≈ 0.0009 (n=7 observées) |
| Naïf saisonnier | Moyenne du même mois | RMSE ≈ 0.0124 (n=208) |
| **XGBoost** | Meilleur modèle tabulaire | RMSE J+1 ≈ 0.0013 test, SHAP explicable |
| **LSTM** (TF, seq=30j) | Deep learning | RMSE J+1 ≈ 0.0196 test observé |
| IsolationForest | Détection d'anomalies | contamination=0.05 **paramètre déclaré**, ~70 anomalies/zone |

**SHAP (XGBoost, zone M02)** : `ndvi_lag1`, `ndvi_lag2`, `ndvi_lag7`,
`ndvi_lag3`, `doy_cos` — la persistance spectrale domine, puis la saisonnalité.

**FWI (CFFDRS)** : implémentation de référence `cffdrs-fire`
(FFMC→DMC→DC→ISI→BUI→FWI→DSR), chaîne journalière sur 2 527 jours de météo
réelle. **FWI max = 41.1 le 2026-08-03** — pics toujours en août, cohérent
avec le climat méditerranéen du Rif. Codes de démarrage printaniers fixes
documentés (FFMC=85, DMC=15, DC=15).

**MLflow** : chaque run loggé (paramètres, features, métriques) dans
`ml-service/mlruns`.

*Limite honnête* : les cibles observées sont mensuelles → n faible sur
l'horizon long ; les métriques multi-J sont indicatives, pas des garanties.

## 6. Functionalités

| Écran | Contenu |
|---|---|
| **Dashboard** | KPIs santé/risques/alertes, situation auto-générée, tendances 7 j |
| **Carte** | Choroplèthe NDVI (Sentinel-2), image Esri, capteurs (simulés, ambre), GBIF (teal), popup avec source/date |
| **Frise temporelle** | Navigation dates observées + horizon prévision J+7 |
| **Alertes** | Cycle de vie complet : new → acknowledged → in_progress → resolved / false_positive, actions tracées |
| **Labo ML** | Tableau comparatif modèles × horizons, FWI top-10, SHAP, anomalies |
| **Simulateur 3D** | Jumeau Three.js : mailles extrudées ∝ NDVI, couleur ∝ risque, sliders What-If météo (heuristique **étiquetée**, pas le modèle) |
| **Biodiversité** | KPIs + top espèces + répartition par règne (GBIF réel) |
| **Assistant** | RAG sur docs + KPIs réels via Ollama ; **mode dégradé** factuel si Ollama absent |
| **Rapports** | PDF de synthèse (KPIs, alertes, FWI, GBIF) en 1 clic |
| **Démo** | Parcours guidé 8 étapes ~5 min |
| **Admin** | Seuils de scoring, santé des services |

## 7. IoT & MQTT

- Mosquitto embarqué ; topic `forest/{zone}/reading`.
- `iot_sim.py` : 12 capteurs simulés (4 types) répartis sur la parcelle,
  valeurs ancrées à la météo Open-Meteo observée + cycle diurne + bruit.
- `mqtt_ingest.py` : subscriber persistant → table `sensor_readings`
  (`nature='simulated'` sur chaque ligne).
- ⚠️ *Honnêteté* : aucun matériel réel — c'est un simulateur de flux,
  présenté comme tel dans l'UI et les rapports.

## 8. Sécurité & qualité

- JWT (access 15 min) + refresh en cookie httpOnly ; RBAC serveur
  (admin / agent / researcher) vérifié dans les claims.
- Rate limiting (Flask-Limiter), CORS restreint, secrets par env.
- Tests backend pytest (auth, health) ; CI GitHub Actions
  (lint + tests + build).
- Compte rendu d'audit Phase 0 dans `docs/AUDIT.md` : contradictions des
  anciens CDC documentées (chiffres non reproductibles écartés).

## 9. Limites connues (transparence)

1. Emprise parcelle **approximative** (pas de plan cadastral SIG).
2. Scènes Sentinel-2 **mensuelles** (pas exhaustives) → couverture 2023+.
3. Pas de MNT réel : le 3D utilise NDVI comme proxy de hauteur.
4. Assistant en **mode dégradé** tant qu'Ollama n'est pas déployé.
5. LSTM sous-performe XGBoost sur ce jeu (peu de cibles) — rapporté tel quel.
6. Schéma DB via `create_all()` (pas encore de migrations Alembic versionnées).

## 10. Reproduction

```bash
docker compose up -d --build          # stack complète
docker compose exec backend python -m app.seed            # comptes démo
docker compose exec backend python -m app.pipeline.zones  # maillage
docker compose exec backend python -m app.pipeline.ingest_weather
docker compose exec backend python -m app.pipeline.ingest_satellite --monthly
docker compose exec backend python -m app.pipeline.ingest_gbif
docker compose exec backend python -m app.pipeline.iot_sim --once
docker compose exec ml python -m app.train                # modèles (~1-2 h)
# → http://localhost:5173  (admin@forest.local / Admin2026!)
```

---

*Captures d'écran : voir `docs/screenshots/`.*
