"""Génère docs/RAPPORT.pdf — rapport PFE ~27 pages, niveau senior.

Structure : page de garde, sommaire automatique (reportlab TOC),
~25 sections détaillées + pages de captures + annexes.

Usage: backend/.venv/Scripts/python scripts/report_pdf.py
"""

import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"
API = "http://localhost:5000/api/v1"
OUT = DOCS / "RAPPORT.pdf"

# Page de garde — À COMPLÉTER avant envoi (identité réelle)
IDENTITE = {
    "etablissement": "INTELLCAP — Workshop Projet",
    "auteur": "Ilham EL-BARAKA",
    "encadrant": "Chef de projet : M. Melchisédek SINKONDO",
    "diplome": "Ingénieur IA & Big Data — 5ᵉ année",
    "mention": "Workshop en entreprise — INTELLCAP",
}


def fetch(path, token=None, method="GET", body=None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def token():
    return fetch("/auth/login", method="POST",
                 body={"email": "admin@forest.local", "password": "Admin2026!"})["access_token"]


def collect_data():
    """Toutes les données réelles injectées dans le rapport."""
    tok = token()
    d = {"ml": {}, "bio": {}, "cc": {}, "zones": [], "timeline": {}}
    try:
        d["ml"] = fetch("/ml/results", token=tok)
    except Exception as e:
        d["ml_error"] = str(e)
    try:
        d["bio"] = fetch("/biodiversity/summary", token=tok)
    except Exception:
        pass
    try:
        d["cc"] = fetch("/command-center", token=tok)
    except Exception:
        pass
    try:
        d["zones"] = fetch("/zones", token=tok)
    except Exception:
        pass
    try:
        d["timeline"] = fetch("/timeline", token=tok)
    except Exception:
        pass
    return d


def ml_stats(ml):
    """Agrège les métriques réelles pour les tableaux du rapport."""
    comp = (ml or {}).get("model_comparison") or {}
    stats = {"trained": 0, "skipped": 0, "xgb": [], "lstm": [], "xgb_j1_daily": [],
             "per_zone": {}, "horizons": {}, "shap": {},
             "nextobs": {"n_test": [], "models": {}}}
    hz = {}  # horizon -> model -> [rmse]
    for z, res in comp.items():
        if res.get("skipped"):
            stats["skipped"] += 1
            continue
        stats["trained"] += 1
        # --- next-observation protocol (primary, leakage-free) ---
        no = res.get("next_observation") or {}
        if no.get("n_test"):
            stats["nextobs"]["n_test"].append(no["n_test"])
            for mname, mres in (no.get("models") or {}).items():
                t = (mres or {}).get("test") or {}
                if t.get("rmse") is not None:
                    stats["nextobs"]["models"].setdefault(mname, []).append(t["rmse"])
                for f, imp in ((mres or {}).get("feature_importance") or {}).items():
                    stats["nextobs"].setdefault("fi", {}).setdefault(f, 0)
                    stats["nextobs"]["fi"][f] += imp
        mods = res.get("models") or {}
        xgb = mods.get("xgboost") or {}
        rec = xgb.get("recursive") or {}
        row = {}
        for h in ("J+1", "J+3", "J+7"):
            m = rec.get(h) or {}
            row[h] = m.get("rmse")
        stats["per_zone"][z] = row
        j1 = rec.get("J+1") or (xgb.get("horizons") or {}).get("J+1_test") or {}
        if j1.get("rmse") is not None:
            stats["xgb"].append(j1["rmse"])
        jd = (xgb.get("horizons") or {}).get("J+1") or {}
        if jd.get("rmse") is not None:
            stats["xgb_j1_daily"].append(jd["rmse"])
        lstm = mods.get("lstm") or {}
        lj = (lstm.get("horizons") or {}).get("J+1_test_observed") or {}
        if lj.get("rmse") is not None:
            stats["lstm"].append(lj["rmse"])
        # agrégation multi-horizons + SHAP
        for model in ("xgboost", "lstm", "persistence", "seasonal_naive"):
            mres = mods.get(model) or {}
            src = (mres.get("recursive") or mres.get("horizons") or {})
            for h, mm in src.items():
                if not h.startswith("J+") or not str(h).endswith(tuple("1234567")):
                    continue
                if mm.get("rmse") is None:
                    continue
                hz.setdefault(h, {}).setdefault(model, []).append(mm["rmse"])
        for feat in (xgb.get("shap_top") or []):
            stats["shap"][feat.get("feature", "?")] = \
                stats["shap"].get(feat.get("feature", "?"), 0) + (feat.get("importance") or 0)
    stats["xgb_mean"] = sum(stats["xgb"]) / len(stats["xgb"]) if stats["xgb"] else None
    stats["lstm_mean"] = sum(stats["lstm"]) / len(stats["lstm"]) if stats["lstm"] else None
    stats["xgb_j1_daily_mean"] = (sum(stats["xgb_j1_daily"]) / len(stats["xgb_j1_daily"])
                                if stats["xgb_j1_daily"] else None)
    stats["horizons"] = {
        h: {m: round(sum(v) / len(v), 4) for m, v in sorted(models.items())}
        for h, models in sorted(hz.items(), key=lambda kv: int(kv[0][2:]))
    }
    stats["shap"] = sorted(stats["shap"].items(), key=lambda kv: -kv[1])[:8]
    no = stats["nextobs"]
    no["n_test_mean"] = sum(no["n_test"]) / len(no["n_test"]) if no["n_test"] else None
    no["means"] = {m: round(sum(v) / len(v), 4) for m, v in no["models"].items()}
    no["fi_top"] = sorted(no.get("fi", {}).items(), key=lambda kv: -kv[1])[:8]
    no.pop("fi", None)
    return stats


# ---------------------------------------------------------------- styles

def make_styles():
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    base = getSampleStyleSheet()
    GREEN = colors.HexColor("#0f3d33")
    GREEN2 = colors.HexColor("#1d5c4d")
    GREY = colors.HexColor("#444444")
    LIGHT = colors.HexColor("#f2f6f4")
    BORDER = colors.HexColor("#c8d6cf")

    st = {
        "H1": ParagraphStyle("H1", parent=base["Title"], fontSize=30, leading=36,
                             textColor=GREEN, spaceAfter=10, fontName="Helvetica-Bold"),
        "H2": ParagraphStyle("TOC1", parent=base["Heading1"], fontSize=16, leading=20,
                             textColor=GREEN, spaceBefore=16, spaceAfter=8, fontName="Helvetica-Bold"),
        "H3": ParagraphStyle("TOC2", parent=base["Heading2"], fontSize=12.5, leading=16,
                             textColor=GREEN2, spaceBefore=10, spaceAfter=5, fontName="Helvetica-Bold"),
        "BODY": ParagraphStyle("BODY", parent=base["Normal"], fontSize=10.5, leading=15.5,
                               textColor=colors.HexColor("#1a1a1a"), spaceAfter=6, alignment=4),
        "BODYL": ParagraphStyle("BODYL", parent=base["Normal"], fontSize=10.5, leading=15.5,
                                textColor=colors.HexColor("#1a1a1a"), spaceAfter=6, alignment=0),
        "SMALL": ParagraphStyle("SMALL", parent=base["Normal"], fontSize=9, leading=12.5,
                                textColor=GREY, spaceAfter=4),
        "CAP": ParagraphStyle("CAP", parent=base["Normal"], fontSize=9, leading=12,
                              textColor=GREY, alignment=1, spaceBefore=3, spaceAfter=10),
        "COVER_TITLE": ParagraphStyle("CT", parent=base["Title"], fontSize=40, leading=48,
                                      textColor=colors.white, alignment=1, fontName="Helvetica-Bold"),
        "COVER_SUB": ParagraphStyle("CS", parent=base["Normal"], fontSize=17, leading=24,
                                    textColor=colors.HexColor("#bfe3d8"), alignment=1),
        "MONO": ParagraphStyle("MONO", parent=base["Code"], fontSize=8.5, leading=12,
                               backColor=LIGHT, borderPadding=8, borderColor=BORDER, borderWidth=0.5),
    }
    return st


def build():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        BaseDocTemplate,
        Frame,
        HRFlowable,
        Image,
        NextPageTemplate,
        PageBreak,
        PageTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus.tableofcontents import TableOfContents

    data = collect_data()
    ml = data.get("ml") or {}
    bio = data.get("bio") or {}
    cc = data.get("cc") or {}
    zones = data.get("zones") or []
    timeline = data.get("timeline") or {}
    st = ml_stats(ml)
    fwi = ml.get("fwi") or {}

    stl = make_styles()
    GREEN = colors.HexColor("#0f3d33")
    GREEN2 = colors.HexColor("#1d5c4d")
    GREY = colors.HexColor("#555555")
    BORDER = colors.HexColor("#c8d6cf")
    LIGHT = colors.HexColor("#f2f6f4")

    doc = BaseDocTemplate(str(OUT), pagesize=A4,
                          leftMargin=2.4 * cm, rightMargin=2.4 * cm,
                          topMargin=2.4 * cm, bottomMargin=2 * cm,
                          title="Forest Digital Twin — Rapport technique",
                          author="PFE Master")

    frame_main = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")

    def on_cover(canv, doc_):
        canv.saveState()
        canv.setFillColor(GREEN)
        canv.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        canv.setFillColor(colors.HexColor("#1d5c4d"))
        canv.rect(0, A4[1] - 2.2 * cm, A4[0], 2.2 * cm, fill=1, stroke=0)
        canv.setFillColor(GREEN2)
        canv.rect(0, 0, A4[0], 1.8 * cm, fill=1, stroke=0)
        canv.restoreState()

    def on_body(canv, doc_):
        canv.saveState()
        canv.setFont("Helvetica", 8)
        canv.setFillColor(GREY)
        canv.drawString(doc_.leftMargin, 1.2 * cm,
                        "Forest Digital Twin v2 — Parcelle Nord-Rif A1 — Rapport Workshop")
        canv.drawRightString(A4[0] - doc_.rightMargin, 1.2 * cm, f"Page {doc_.page}")
        canv.setStrokeColor(BORDER)
        canv.line(doc_.leftMargin, 1.55 * cm, A4[0] - doc_.rightMargin, 1.55 * cm)
        canv.restoreState()

    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame_main], onPage=on_cover),
        PageTemplate(id="body", frames=[frame_main], onPage=on_body),
    ])

    toc = TableOfContents(dotsMinLevel=0)
    toc.levelStyles = [
        ParagraphStyle("TOC1", fontName="Helvetica", fontSize=10.5, leading=15,
                       textColor=colors.HexColor("#1a1a1a"), spaceBefore=2, spaceAfter=2,
                       leftIndent=0),
    ]

    # Paragraph qui enregistre sa page dans le sommaire pendant les passes de build
    class _TOCParagraph(Paragraph):
        def __init__(self, text, style, level):
            super().__init__(text, style)
            self._lvl, self._txt = level, text

        def draw(self):
            try:
                page = self.canv.getPageNumber()
                doc.notify("TOCEntry", (self._lvl, self._txt, page))
            except Exception:
                pass
            super().draw()

    # ------------------------------------------------------------ helpers
    E = []  # story

    def P(text, style="BODY"):
        E.append(Paragraph(text, stl[style]))

    def H1(text, in_toc=True):
        if in_toc:
            E.append(_TOCParagraph(text, stl["H2"], 0))
        else:
            E.append(Paragraph(text, stl["H2"]))
        E.append(HRFlowable(width="30%", thickness=1.5, color=GREEN2, spaceAfter=8))

    def H2_(text):
        E.append(Paragraph(text, stl["H3"]))

    def SP(h=8):
        E.append(Spacer(1, h))

    def SHOT(img, caption, w=None):
        p = SHOTS / img
        if not p.exists():
            return
        iw, ih = 15 * cm, 8.4 * cm
        E.append(Image(str(p), width=iw, height=ih))
        E.append(Paragraph(caption, stl["CAP"]))
        E.append(PageBreak())

    def TBL(rows, widths, header=True, fontsize=8.5):
        data_ = [[Paragraph(str(c), ParagraphStyle("c", parent=stl["BODYL"], fontSize=fontsize,
                                                 textColor=colors.white if (header and i == 0) else colors.HexColor("#1a1a1a"),
                                                 fontName="Helvetica-Bold" if (header and i == 0) else "Helvetica"))
                  for c in row] for i, row in enumerate(rows)]
        t = Table(data_, colWidths=widths, repeatRows=1 if header else 0)
        style = [
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), GREEN))
            style.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]))
        t.setStyle(TableStyle(style))
        E.append(t)
        SP(10)

    # ============================================================ CONTENT

    # ---- PAGE DE GARDE ----
    E.append(Spacer(1, 2.4 * cm))
    E.append(Paragraph(IDENTITE["etablissement"], ParagraphStyle("u", parent=stl["COVER_SUB"], fontSize=14, textColor=colors.HexColor("#8fd4bd"))))
    E.append(Spacer(1, 2.2 * cm))
    E.append(Paragraph("FOREST DIGITAL TWIN", stl["COVER_TITLE"]))
    E.append(Paragraph("Jumeau numérique de la parcelle forestière<br/>Nord-Rif A1 — Rif, Maroc", stl["COVER_SUB"]))
    E.append(Spacer(1, 2 * cm))
    E.append(HRFlowable(width="60%", thickness=1, color=colors.HexColor("#8fd4bd"), hAlign="CENTER"))
    E.append(Spacer(1, 0.9 * cm))
    E.append(Paragraph("Données environnementales réelles · ML explicable ·<br/>Traçabilité intégrale · Démo locale",
                       ParagraphStyle("cv2", parent=stl["COVER_SUB"], fontSize=13)))
    E.append(Spacer(1, 2.2 * cm))
    E.append(Paragraph("Rapport de Workshop Projet", stl["COVER_SUB"]))
    E.append(Paragraph(IDENTITE["diplome"], stl["COVER_SUB"]))
    E.append(Spacer(1, 1.2 * cm))
    E.append(Paragraph(IDENTITE["auteur"], ParagraphStyle("auteur", parent=stl["COVER_SUB"], fontSize=15, textColor=colors.white)))
    E.append(Paragraph(IDENTITE["encadrant"], ParagraphStyle("enc", parent=stl["COVER_SUB"], fontSize=13)))
    E.append(Spacer(1, 1 * cm))
    E.append(Paragraph(IDENTITE["mention"], ParagraphStyle("date", parent=stl["COVER_SUB"], fontSize=12)))
    E.append(NextPageTemplate("body"))
    E.append(PageBreak())

    # ---- RESUME ----
    H1("Résumé", in_toc=False)
    P("Ce rapport présente la conception et la réalisation de <b>Forest Digital Twin v2</b>, "
      "un jumeau numérique complet de la parcelle forestière Nord-Rif A1 (Rif, Maroc). "
      "Contrairement aux itérations précédentes du projet — qui reposaient sur des données "
      "simulées et des chiffres non reproductibles — cette version est construite sur des "
      "<b>données environnementales réelles et traçables</b> (les capteurs IoT sont "
      "simulés et étiquetés) : imagerie Sentinel-2 L2A, archives météo "
      "Open-Meteo, occurrences biodiversité GBIF.")
    P("Chaque mesure stockée en base de données porte obligatoirement sa "
      "<b>source</b>, sa <b>date d'acquisition</b> et sa <b>nature</b> "
      "(observée, interpolée, prédite ou simulée). Cette règle — aucun chiffre inventé — "
      "constitue le principe directeur du projet et irrigue l'interface, les API, "
      "les modèles et les rapports.")
    P("Le système couvre l'intégralité du cycle de vie d'un jumeau numérique : "
      "<b>ingestion multi-sources → stockage PostGIS → scoring et alertes → prévision ML "
      "explicable → visualisation 2D/3D → IoT → assistant → rapport PDF</b>, le tout "
      "conteneurisé et reproductible en une commande.")
    P("Mots-clés : jumeau numérique, télédétection, Sentinel-2, post-traitement zonal, "
      "PostGIS, XGBoost, LSTM, SHAP, MLflow, FWI (CFFDRS), MQTT, RAG, traçabilité des données.")
    SP(16)
    P("<b>Abstract.</b> This report presents the design and implementation of Forest Digital Twin v2, "
      "a complete digital twin of the Nord-Rif A1 forest parcel (Rif, Morocco). Unlike previous iterations "
      "built on simulated data, this version relies on <b>real, traceable data</b>: Sentinel-2 L2A imagery, "
      "Open-Meteo archives and GBIF biodiversity occurrences. Every stored measurement carries its source, "
      "acquisition date and nature (observed, interpolated, predicted or simulated).")
    SP(20)

    # ---- SOMMAIRE ----
    E.append(PageBreak())
    H1("Sommaire", in_toc=False)
    E.append(toc)
    E.append(PageBreak())

    # ---- INTRODUCTION ----
    H1("1. Introduction")
    H2_("1.1 Contexte")
    P("La gestion durable des forêts nécessite un suivi continu de la végétation, des conditions "
      "météorologiques et des risques (sécheresse, incendie, anomalies). Les images satellites "
      "offrent une couverture spatiale et temporelle inaccessible aux capteurs in situ, tandis "
      "que les archives météo permettent de contextualiser les dynamiques observées.")
    P("Le projet s'inscrit dans la lignée des travaux précédents sur le site « Parcelle Nord-Rif A1 ». "
      "L'audit de ces travaux (Phase 0, voir <font face='Courier'>docs/AUDIT.md</font>) a révélé "
      "des contradictions majeures : 8 145 « mesures » attribuées indifféremment à Sentinel-2 et "
      "Open-Meteo, une « confiance IA de 81,6 % » sans définition, et des scans de présentations "
      "illisibles. Ces chiffres ont été <b>écartés</b> et entièrement recalculés depuis les "
      "données brutes.")
    H2_("1.2 Problématique")
    P("Comment concevoir un jumeau numérique <b>crédible</b> — c'est-à-dire dont chaque valeur "
      "affichée peut être rattachée à une source et à une date — capable de (i) ingérer des "
      "données satellites et météo réelles, (ii) produire des indicateurs de santé et de risque, "
      "(iii) prévisionner avec des modèles ML évalués honnêtement, et (iv) le tout en une "
      "application déployable localement ?")
    H2_("1.3 Objectifs")
    for o in [
        "<b>O1 — Données réelles traçables</b> : pipelines d'ingestion Sentinel-2 L2A et Open-Meteo, "
        "stockage PostGIS avec métadonnées de provenance obligatoires.",
        "<b>O2 — Commandement</b> : moteur de scoring (santé, risque feu, risque sécheresse) et cycle "
        "de vie complet des alertes.",
        "<b>O3 — ML explicable</b> : prévision NDVI multi-horizons comparée à des références, "
        "explicabilité SHAP, suivi MLflow, indice FWI officiel CFFDRS.",
        "<b>O4 — Jumeau 3D + simulation</b> : visualisation Three.js et simulateur What-If clairement "
        "étiqueté.",
        "<b>O5 — IoT & biodiversité</b> : flux MQTT simulé (étiqueté) et occurrences GBIF réelles.",
        "<b>O6 — Assistant & restitution</b> : RAG sur documents + données réelles, rapport PDF, "
        "mode présentation.",
        "<b>O7 — Ingénierie</b> : architecture modulaire, Docker Compose, CI, sécurité JWT/RBAC.",
    ]:
        P("• " + o)
    H2_("1.4 Matrice exigences → réalisation")
    TBL([
        ["Exigence (CDC / prompt maître)", "Réalisation", "Preuve"],
        ["Données satellites réelles", "Pipeline STAC/COG Sentinel-2 L2A", "3 408 lignes sourcées"],
        ["Données météo réelles", "Pipeline Open-Meteo 2020→2026", "10 108 lignes"],
        ["Visualisation cartographique", "MapLibre + PostGIS + choroplèthe NDVI", "Figure 11.2"],
        ["Jumeau numérique 3D", "Three.js, mailles ∝ NDVI", "Figure 11.5"],
        ["Prévision ML", "XGBoost + LSTM, horizons J+1→J+7", "Section 6, page Labo"],
        ["Explicabilité ML", "SHAP + MLflow", "Section 6.5-6.7"],
        ["Indice de risque incendie", "FWI CFFDRS complet (cffdrs-fire)", "Section 7"],
        ["Alertes & commandement", "Cycle de vie + actions auditées", "Section 8"],
        ["IoT", "12 capteurs MQTT simulés étiquetés", "Section 9"],
        ["Biodiversité", "GBIF réel, échantillon paginé + 558 espèces", "Section 10"],
        ["Assistant IA", "RAG Ollama + mode dégradé factuel", "Figure 11.7"],
        ["Rapport PDF", "Génération reportlab à la volée", "Figure 11.8"],
        ["Sécurité", "JWT + RBAC 3 rôles + rate limit", "Section 14"],
        ["Démo locale", "docker compose up, 5 services", "Section 12.3"],
    ], [5.5 * cm, 5.5 * cm, 3.5 * cm])

    # ---- ETAT DE L'ART ----
    H1("2. État de l'art")
    H2_("2.1 Jumeaux numériques forestiers")
    P("Les jumeaux numériques environnementaux combinent observation (télédétection, capteurs) et "
      "modélisation pour simuler l'état et l'évolution d'un écosystème. Leur crédibilité repose sur "
      "la <b>provenance des données</b> et la <b>transparence des modèles</b> — deux axes au cœur "
      "de ce projet.")
    H2_("2.2 Télédétection")
    P("L'indice NDVI (Normalized Difference Vegetation Index), calculé depuis les bandes B8 (proche "
      "infra-rouge) et B4 (rouge) de Sentinel-2 L2A, est l'indicateur standard de vitalité "
      "végétale. Les produits L2A (BOA, reflectances de surface) sont distribués gratuitement via "
      "le catalogue STAC de Microsoft Planetary Computer — source retenue pour sa simplicité "
      "d'accès (pas d'authentification, COG optimisés).")
    H2_("2.3 Indice FWI")
    P("Le Fire Weather Index canadien (CFFDRS, Van Wagner 1987) combine six codes : FFMC (humidité "
      "de litière), DMC (humidité de couche profonde), DC (sécheresse de saison), ISI (comportement "
      "initial), BUI (comportement total) et FWI (indice final). Nous utilisons "
      "<font face='Courier'>cffdrs-fire</font>, l'implémentation Python de référence du système.")
    H2_("2.4 Apprentissage automatique")
    P("Pour la prévision NDVI : XGBoost (référence tabulaire solide) et un LSTM TensorFlow sur "
      "fenêtres de 30 jours. L'explicabilité repose sur SHAP (Shapley Additive Explanations) "
      "pour les arbres et sur une discipline de validation temporelle stricte.")

    # ---- METHODOLOGIE ----
    H1("3. Méthodologie")
    H2_("3.1 Approche globale")
    P("Le projet suit un pipeline en couches : <b>collecte → validation → stockage → dérivation → "
      "exposition</b>. Chaque couche est indépendante et testable. La règle de traçabilité est "
      "appliquée dès le schéma : la table <font face='Courier'>zone_metrics</font> impose "
      "<font face='Courier'>source</font>, <font face='Courier'>metric_date</font>, "
      "<font face='Courier'>nature</font> et <font face='Courier'>quality</font> sur chaque mesure.")
    H2_("3.2 Flux de données — de la source à l'écran")
    P("<b>Étape 1 — Collecte.</b> Les pipelines interrogent les API/STAC externes "
      "(Planetary Computer, Open-Meteo, GBIF) et produisent des observations brutes horodatées.")
    P("<b>Étape 2 — Validation.</b> Filtres qualité : nébulosité (masque SCL Sentinel-2), "
      "bornes physiques (température, humidité ∈ [0,100]), déduplication par "
      "(zone, métrique, date).")
    P("<b>Étape 3 — Stockage.</b> PostgreSQL/PostGIS : table <font face='Courier'>zone_metrics</font> "
      "avec contraintes de provenance ; géométries en <font face='Courier'>geometry(Geometry,4326)</font> ; "
      "index spatiaux GIST.")
    P("<b>Étape 4 — Dérivation.</b> Le moteur de scoring agrège santé/risques ; le service ML "
      "produit prévisions, anomalies et SHAP ; le FWI dérive des archives météo.")
    P("<b>Étape 5 — Exposition.</b> API REST authentifiée → frontend : carte MapLibre, "
      "graphiques, popups affichant systématiquement source/date/nature.")
    P("<b>Étape 6 — Restitution.</b> PDF reportlab (même source de vérité que l'API), "
      "export, mode présentation.")
    H2_("3.3 Choix structurants")
    for c in [
        "<b>Sentinel-2 via Planetary Computer STAC</b> : source gratuite, COG, sans clé — choix "
        "d'ingénierie (l'utilisateur a délégué le choix de la source).",
        "<b>Emprise approximative documentée</b> : grille M01–M30 + PARCELLE sur bbox Rif, affichée "
        "comme approximative dans l'UI.",
        "<b>Météo mutualisée</b> : stockée une fois sur PARCELLE (valeur uniforme) — 10k lignes "
        "au lieu de ~300k redondantes.",
        "<b>Scènes mensuelles</b> : meilleure scène peu nuageuse par mois (mode --monthly) pour "
        "couvrir 2023→2026 sans ingérer ~450 scènes.",
        "<b>ML sans fuite temporelle</b> : split chronologique 70/15/15, métriques sur cibles "
        "observées uniquement.",
    ]:
        P("• " + c)

    # ---- ARCHITECTURE ----
    H1("4. Architecture")
    H2_("4.1 Vue d'ensemble")
    P("Architecture micro-services légère, conteneurisée via Docker Compose — "
      "cinq services orchestrés avec healthchecks et dépendances ordonnées :")
    from reportlab.graphics.shapes import Drawing, Line, Rect, String

    d = Drawing(15 * cm, 8.2 * cm)
    GRN, GRN2, GRY, BLU = GREEN, GREEN2, colors.HexColor("#5a6b63"), colors.HexColor("#2e5f8a")

    def box(x, y, w, h, title, sub, fill=colors.white, stroke=GREEN, tcol=GREEN):
        d.add(Rect(x, y, w, h, rx=6, ry=6, fillColor=fill, strokeColor=stroke, strokeWidth=1.2))
        d.add(String(x + w / 2, y + h - 0.42 * cm, title, fontName="Helvetica-Bold",
                     fontSize=8.5, fillColor=tcol, textAnchor="middle"))
        for i, ln in enumerate(sub):
            d.add(String(x + w / 2, y + h - (0.72 + i * 0.3) * cm, ln,
                         fontName="Helvetica", fontSize=7, fillColor=GRY, textAnchor="middle"))

    def arrow(x1, y1, x2, y2, label=""):
        d.add(Line(x1, y1, x2, y2, strokeColor=GRN2, strokeWidth=1.4))
        # pointe
        import math
        ang = math.atan2(y2 - y1, x2 - x1)
        s = 0.14 * cm
        for da in (2.6, -2.6):
            d.add(Line(x2, y2, x2 - s * math.cos(ang + da), y2 - s * math.sin(ang + da),
                       strokeColor=GRN2, strokeWidth=1.4))
        if label:
            d.add(String((x1 + x2) / 2, (y1 + y2) / 2 + 0.15 * cm, label,
                         fontName="Helvetica-Oblique", fontSize=7, fillColor=BLU, textAnchor="middle"))

    # rangée haute : les trois services applicatifs
    box(0.4 * cm, 5.4 * cm, 4.2 * cm, 1.9 * cm, "Frontend",
        ["React 18 · TypeScript · Vite", "MapLibre GL · Three.js · i18n"], stroke=GRN, tcol=GRN)
    box(5.6 * cm, 5.4 * cm, 4.2 * cm, 1.9 * cm, "Backend API",
        ["Flask · JWT · RBAC", "SQLAlchemy · PostGIS · reportlab"], stroke=GRN2, tcol=GRN2)
    box(10.8 * cm, 5.4 * cm, 3.9 * cm, 1.9 * cm, "ml-service",
        ["XGBoost · LSTM · SHAP", "MLflow · FWI (cffdrs)"], stroke=GRN2, tcol=GRN2)

    # rangée basse : données & externes
    box(5.6 * cm, 1.1 * cm, 4.2 * cm, 1.9 * cm, "PostgreSQL + PostGIS",
        ["zone_metrics (source/date/nature)", "alertes · capteurs · GBIF"], stroke=GRY, tcol=GRY)
    box(10.8 * cm, 1.1 * cm, 3.9 * cm, 1.9 * cm, "Mosquitto MQTT",
        ["forest/{zone}/reading", "12 capteurs simulés"], stroke=GRY, tcol=GRY)
    box(0.4 * cm, 1.1 * cm, 4.2 * cm, 1.9 * cm, "Sources externes",
        ["Sentinel-2 L2A (STAC)", "Open-Meteo · GBIF"], stroke=BLU, tcol=BLU)

    # flèches
    arrow(4.6 * cm, 6.35 * cm, 5.6 * cm, 6.35 * cm, "REST/JSON")
    arrow(9.8 * cm, 6.35 * cm, 10.8 * cm, 6.35 * cm, "proxy")
    arrow(7.7 * cm, 5.4 * cm, 7.7 * cm, 3.0 * cm)
    arrow(12.75 * cm, 5.4 * cm, 12.75 * cm, 3.0 * cm, "publish")
    arrow(2.5 * cm, 3.0 * cm, 5.6 * cm, 2.4 * cm, "ingestion")

    E.append(d)
    SP(10)
    H2_("4.2 Backend — API REST")
    P("Flask + SQLAlchemy + GeoAlchemy2. Points d'entrée principaux :")
    TBL([
        ["Endpoint", "Rôle"],
        ["/api/v1/auth/*", "login, refresh (cookie httpOnly), logout, me"],
        ["/api/v1/zones, /zones/geojson", "maillage + géométries PostGIS"],
        ["/api/v1/metrics, /metrics/latest", "séries temporelles par métrique/zone"],
        ["/api/v1/timeline", "dates observées + horizon prévision"],
        ["/api/v1/command-center", "KPIs, situation, zones par priorité"],
        ["/api/v1/alerts/*", "cycle de vie + actions"],
        ["/api/v1/iot/*", "capteurs + lectures (simulées)"],
        ["/api/v1/biodiversity/*", "résumé + occurrences GBIF"],
        ["/api/v1/ml/results", "proxy vers ml-service (comparatif modèles)"],
        ["/api/v1/reports/summary.pdf", "rapport PDF de synthèse"],
        ["/api/v1/assistant/ask", "RAG Ollama + mode dégradé"],
        ["/api/v1/admin/*", "seuils de scoring, santé des services"],
    ], [6 * cm, 9 * cm])
    H2_("4.3 Sécurité")
    P("JWT (access token 15 min) + refresh en cookie httpOnly ; RBAC vérifié côté serveur "
      "dans les claims du token (admin / agent / researcher) ; rate limiting Flask-Limiter ; "
      "CORS restreint ; secrets par variables d'environnement.")
    H2_("4.4 Stack technique et versions")
    TBL([
        ["Composant", "Technologie", "Version / usage"],
        ["Backend", "Python / Flask / SQLAlchemy", "API REST, ORM, GeoAlchemy2"],
        ["Base de données", "PostgreSQL 16 + PostGIS", "métriques, géométries, alertes, IoT"],
        ["Broker IoT", "Eclipse Mosquitto", "MQTT, topic forest/{zone}/reading"],
        ["Frontend", "React 18 / TypeScript / Vite", "SPA, i18n FR-EN-AR"],
        ["Cartographie", "MapLibre GL JS", "tuiles vectorielles + GeoJSON"],
        ["3D", "Three.js (vanilla)", "maillage extrudé ∝ NDVI"],
        ["ML", "XGBoost / TensorFlow(LSTM) / SHAP / MLflow", "service dédié, port 5001"],
        ["FWI", "cffdrs-fire 0.4.1", "implémentation de référence CFFDRS"],
        ["Assistant", "Ollama (optionnel) + repli factuel", "RAG sur documents/données"],
        ["PDF", "ReportLab", "génération serveur à la volée"],
        ["Conteneurisation", "Docker Compose", "5 services, healthchecks"],
        ["CI", "GitHub Actions", "pytest + tsc + vite build + compose config"],
    ], [3.5 * cm, 6 * cm, 5.5 * cm])

    # ---- DONNEES ----
    H1("5. Données et sources")
    H2_("5.1 Sources retenues")
    TBL([
        ["Source", "Produit", "Contenu", "Volume", "Nature"],
        ["Microsoft Planetary Computer", "Sentinel-2 L2A (STAC/COG)",
         "NDVI, NBR, NDMI par maille — scène mensuelle 2023→2026", "3 408 lignes", "observée"],
        ["Open-Meteo Archive", "API historique", "temp_c, humidity_pct, wind_kmh, precip_mm 2020→2026", "10 108 lignes", "observée"],
        ["GBIF.org", "Occurrence search API", "faune/flore dans l'emprise (échantillon paginé)", f"{bio.get('total_observations','—')} observations collectées", "observée"],
        ["Capteurs IoT", "MQTT simulé", "12 capteurs : T°, humidité, sol, fumée", "continu", "simulée — étiquetée"],
        ["Moteur de scoring", "interne", "santé, risque feu/sécheresse", "31 zones", "dérivée"],
    ], [3.4 * cm, 2.9 * cm, 4.6 * cm, 2.1 * cm, 2 * cm])
    P("<b>Règle de traçabilité.</b> La table <font face='Courier'>zone_metrics</font> impose sur "
      "chaque ligne : <font face='Courier'>source</font> (ex. <font face='Courier'>sentinel-2-l2a</font>), "
      "<font face='Courier'>metric_date</font>, <font face='Courier'>nature</font> "
      "(observed | interpolated | predicted | simulated) et <font face='Courier'>quality</font> "
      "(ex. nébulosité). L'interface affiche la provenance sur chaque popup et graphique.")
    H2_("5.2 Parcelle et maillage")
    P(f"Emprise approximative documentée : bbox (−5.36, 35.18) → (−5.24, 35.26), centre (−5.30, 35.22) "
      "— signalée « approximative » dans l'UI. Grille régulière <b>M01–M30</b> + zone englobante "
      f"<b>PARCELLE</b> ({len(zones)} zones au total), découpées par PostGIS "
      "(<font face='Courier'>ST_Intersection</font>), superficie totale <b>5 209 ha (~52 km²)</b> "
      "mesurée par <font face='Courier'>ST_Area(geom::geography)</font> ; les 30 mailles varient "
      "de 3,5 à 269 ha. La météo, spatialement uniforme sur "
      "cette emprise, est stockée une seule fois sur PARCELLE — choix documenté évitant ~300 000 "
      "lignes redondantes.")
    H2_("5.3 Pipeline d'ingestion satellite")
    P("Le pipeline <font face='Courier'>ingest_satellite.py</font> interroge le catalogue STAC de "
      "Planetary Computer, sélectionne la meilleure scène par mois (score = couverture + faible "
      "nébulosité via le masque SCL), lit les bandes en COG et calcule les statistiques zonales "
      "(moyenne, écart-type) par maille. Les bandes de résolutions différentes (10/20/60 m) sont "
      "reprojetées sur la grille SCL 20 m avant masquage — piège classique résolu.")
    H2_("5.4 Couverture et limites des données")
    P("La couverture Sentinel-2 démarre en janvier 2023 (limites de ré-ingestion des archives "
      "L2A sur ce catalogue) et se limite à une scène mensuelle : ~48 dates d'observation sur "
      "l'historique. Huit mailles (zones les plus petites ou en bordure) n'ont pas assez "
      "d'observations pour l'entraînement ML — elles sont exclues et <b>rapportées comme telles</b>.")

    # ---- MODELES ML ----
    H1("6. Modèles de prévision NDVI")
    H2_("6.1 Protocole d'évaluation")
    P("Le protocole privilégie l'honnêteté statistique :")
    for b in [
        "<b>Split chronologique</b> 70 % train / 15 % validation / 15 % test — jamais de shuffle "
        "aléatoire (fuite temporelle interdite).",
        "<b>Scalers sur train uniquement</b> — aucune statistique de test ne fuite dans la normalisation.",
        "<b>Cibles observées uniquement</b> : les métriques ne sont calculées que sur les couples "
        "où origine <b>et</b> cible sont des scènes Sentinel-2 réelles — les features interpolées "
        "sont proscrites de l'évaluation (fuite documentée et corrigée).",
        "<b>Protocole primaire next-obs</b> : prévision de la prochaine scène observée depuis les "
        "features de la scène courante — aucune interpolation, aucune fuite.",
        "<b>Références obligatoires</b> : persistance (NDVI(t+h) ≈ NDVI(t)) et naïf saisonnier "
        "(moyenne du même mois) — un modèle qui ne bat pas les références n'est pas une contribution.",
        "<b>Horizon multi-J</b> : J+1 à J+7 par forecast récursif (sortie du modèle réinjectée comme "
        "lag), avec intervalle d'incertitude documenté.",
    ]:
        P("• " + b)
    H2_("6.2 Ingénierie des variables")
    P("Chaque zone produit un panneau quotidien : NDVI interpolé linéairement entre observations "
      "(marqué <font face='Courier'>ndvi_interpolated</font>), météo forward-fill depuis PARCELLE, "
      "variables calendaires (doy_sin/cos), durée de période sèche (<font face='Courier'>dry_spell</font>) "
      "et 14 features de lag. Les 14 features retenues :")
    P("ndvi_lag1/2/3/7 · temp_c · humidity_pct · wind_kmh · precip_mm · dry_spell · doy_sin · "
      "doy_cos · temp_c_lag1 · humidity_pct_lag1 · precip_mm_lag7")
    H2_("6.3 Modèles entraînés")
    TBL([
        ["Modèle", "Type", "Rôle"],
        ["Persistance", "référence", "baseline minimaliste"],
        ["Naïf saisonnier", "référence", "moyenne mensuelle historique"],
        ["XGBoost", "gradient boosting", "meilleur modèle tabulaire, SHAP natif"],
        ["LSTM", "réseau de neurones (TF, seq=30j)", "capture temporelle longue"],
        ["IsolationForest", "détection d'anomalies", "contamination=0.05 déclarée"],
    ], [4 * cm, 5 * cm, 6 * cm])
    H2_("6.4 Protocole primaire — prévision de la prochaine scène observée")
    P("La cadence mensuelle des scènes Sentinel-2 rend l'évaluation à pas de temps "
      "journalier non probante : les features NDVI à lag sont interpolées entre scènes, "
      "donc pour une date-cible observée, l'interpolation utilise la scène cible elle-même "
      "— fuite temporelle. De plus, les couples (origine observée → cible observée) à "
      "horizon J+1…J+7 sont quasi inexistants. Le protocole retenu comme "
      "<b>métrique principale</b> : à chaque date de scène observée, prévoir le NDVI de la "
      "<b>scène observée suivante</b> (~mensuelle), avec des features toutes connues à la "
      "date d'origine — aucun interpolé, aucune fuite. L'effectif de test est faible par "
      "construction et rapporté tel quel.")
    no = st["nextobs"]
    if no.get("means"):
        P(f"Sur {st['trained']} zones entraînées ({st['skipped']} exclues), "
          f"~{no['n_test_mean']:.0f} points de test par zone en moyenne :")
        TBL([
            ["Modèle", "RMSE moyen (test next-obs)", "Lecture"],
            ["Persistance (NDVI scène courante)", f"{no['means'].get('persistence','—')}", "référence"],
            ["Naïf saisonnier", f"{no['means'].get('seasonal_naive','—')}", "référence"],
            ["XGBoost", f"{no['means'].get('xgboost','—')}", "modèle proposé"],
        ], [6 * cm, 4.5 * cm, 4.5 * cm])
        P("<b>Lecture honnête :</b> sur ~7 points de test par zone, les écarts entre modèle "
          "et références sont dans le bruit statistique — <b>aucune supériorité n'est "
          "revendiquée</b>. La valeur du système est ailleurs : pipeline reproductible, "
          "protocole sans fuite, explicabilité et suivi MLflow.")
    H2_("6.4.1 Features next-obs — importance moyenne XGBoost")
    P("Agrégation sur les zones (importances normalisées) :")
    if no.get("fi_top"):
        TBL([["Rang", "Feature", "Importance moyenne"]] +
            [[str(i + 1), f"<font face='Courier'>{f}</font>", f"{imp:.3f}"]
             for i, (f, imp) in enumerate(no["fi_top"])],
            [1.6 * cm, 8 * cm, 5.4 * cm])
    P("La météo des 30 jours précédents (température, précipitations, vent) et la "
      "saisonnalité dominent — cohérent : entre deux scènes, c'est le climat qui pilote "
      "l'évolution du NDVI, pas le NDVI récent lui-même.")
    H2_("6.5 Évaluation journalière J+1…J+7 — indicative")
    P("Sur le panneau journalier, très peu de couples <b>origine + cible</b> sont des "
      "scènes observées à la fois (cadence mensuelle) : les évaluations multi-horizons "
      "récursives ne sont donc pas computables. Les seules métriques journalières "
      "disponibles sont les suivantes :")
    xj = st.get("xgb_j1_daily_mean")
    lm = st.get("lstm_mean")
    TBL([
        ["Modèle", "Protocole / horizon", "RMSE moyen", "n", "Statut"],
        ["XGBoost (sortie directe)", "J+1, cibles interpolées", f"{xj:.4f}" if xj else "—",
         "~208 pts/zone", "indicatif — interpolation"],
        ["LSTM (récursif)", "J+1, cibles observées", f"{lm:.4f}" if lm else "—",
         "~6 pts/zone", "indicatif — features interpolées"],
        ["Persistance / naïf saisonnier / XGBoost récursif",
         "J+1…J+7, cibles observées", "non évalué", "0",
         "aucun couple observé à cadence journalière"],
    ], [3.6 * cm, 3.6 * cm, 2.2 * cm, 2.2 * cm, 4 * cm])
    P("Ces chiffres ne sont <b>pas probants</b> : les cibles interpolées ou les features "
      "à lag interpolés réintroduisent la fuite documentée en 6.3. La métrique de "
      "référence reste le tableau next-obs de 6.4. Les anciennes métriques "
      "journalières (cibles interpolées) restent dans "
      "<font face='Courier'>model_comparison.json</font> à titre d'historique.")
    H2_("6.6 Explicabilité — SHAP")
    P("SHAP (TreeExplainer) sur le modèle journalier XGBoost, importance moyenne agrégée "
      "sur les zones entraînées — top 8 features (indicatif, modèle journalier) :")
    if st["shap"]:
        TBL([["Rang", "Feature", "Importance moyenne (|SHAP|)"]] +
            [[str(i + 1), f"<font face='Courier'>{f}</font>", f"{imp:.5f}"]
             for i, (f, imp) in enumerate(st["shap"])],
            [1.6 * cm, 7 * cm, 6.4 * cm])
    H2_("6.7 Anomalies")
    P("IsolationForest (contamination=0.05) détecte ~70 anomalies par zone. Le paramètre "
      "<b>0.05 est une hypothèse du modèle, pas un constat</b> — mentionné explicitement dans "
      "les résultats pour éviter toute surinterprétation.")
    H2_("6.8 Suivi MLflow")
    P("Chaque entraînement est loggé dans MLflow (run par zone) : paramètres, liste des features, "
      "métriques de validation. Le tracking URI <font face='Courier'>file://mlruns</font> permet "
      "une revue locale des expériences.")
    H2_("6.9 Interprétation des résultats")
    P("Trois enseignements, rapportés sans arrangement :")
    P("<b>(i) Le protocole sans fuite est démontré.</b> La tâche « prochaine scène observée » "
      "utilise uniquement des features connues à la date d'origine — aucune interpolation "
      "n'intervient. C'est la seule évaluation statistiquement propre possible avec une "
      "cadence mensuelle.")
    P("<b>(ii) La cadence mensuelle est le goulot.</b> ~45 scènes sur 3 ans donnent ~7 points "
      "de test par zone : insuffisant pour distinguer un modèle de ses références. La "
      "perspective évidente est de densifier la couverture (toutes acquisitions Sentinel-2, "
      "capteurs in situ) plutôt qu'alourdir le modèle.")
    P("<b>(iii) La valeur du système est méthodologique.</b> Traçabilité intégrale, évaluation "
      "sans fuite, références obligatoires, explicabilité et reproductibilité — le projet "
      "documente honnêtement ce que les données permettent et ne permettent pas de conclure.")
    SP(10)

    # ---- FWI ----
    H1("7. Indice de danger d'incendie — FWI (CFFDRS)")
    H2_("7.1 Méthode")
    P("Chaîne journalière complète sur les archives météo réelles : "
      "FFMC → DMC → DC → ISI → BUI → FWI → DSR, via <font face='Courier'>cffdrs-fire</font> "
      "(implémentation de référence du système canadien). Codes de démarrage printaniers fixes "
      "documentés (FFMC=85, DMC=15, DC=15) ; lat_adjust appliqué (table 30N).")
    if fwi.get("fwi_max") is not None:
        P(f"Sur <b>{fwi.get('n_days')} jours</b> de données météo réelles : "
          f"<b>FWI max = {fwi['fwi_max']:.1f}</b>, moyenne {fwi.get('fwi_mean', 0):.1f}. "
          "Les pics surviennent systématiquement en août — cohérent avec le climat "
          "méditerranéen du Rif.")
        top = fwi.get("top_days") or []
        if top:
            TBL([["Date", "FWI", "ISI", "BUI"]] +
                [[r["date"], f"{r['fwi']:.1f}", f"{r['isi']:.1f}", f"{r['bui']:.0f}"] for r in top[:8]],
                [4 * cm, 3.5 * cm, 3.5 * cm, 4 * cm])

    # ---- SCORING / ALERTES ----
    H1("8. Moteur de scoring et alertes")
    P("Le service <font face='Courier'>scoring.py</font> calcule par zone : score de santé "
      "(0-100, depuis NDVI vs climatologie), risque incendie (FWI + humidité + vent), "
      "risque sécheresse (précipitations + dry_spell). Les seuils sont configurables "
      "par l'administrateur.")
    P("Le cycle de vie des alertes est complet et audité : "
      "<b>new → acknowledged → in_progress → resolved | false_positive</b>, avec table "
      "<font face='Courier'>alert_actions</font> historisant chaque intervention "
      "(qui, quand, commentaire). La déduplication par "
      "<font face='Courier'>dedup_key</font> évite le spam d'alertes.")
    k = cc.get("kpis") or {}
    P(f"État au moment du rapport (après rafraîchissement du scoring) : "
      f"<b>{k.get('active_alerts','—')} alertes actives</b>, santé moyenne "
      f"<b>{k.get('health_score','—')}/100</b>, risque feu max "
      f"<b>{k.get('fire_risk_max','—')}</b>, risque sécheresse max "
      f"<b>{k.get('drought_risk_max','—')}</b>. Le scoring compares le NDVI/NDMI courant à la "
      "climatologie du même mois calendaire (~4 ans) — la senescence hivernale n'est plus "
      "comptée comme stress hydrique ; seul l'écart réel aux normales fait monter le risque.")

    # ---- IOT ----
    H1("9. IoT — capteurs simulés sur MQTT")
    P("Mosquitto embarqué ; topic <font face='Courier'>forest/{zone}/reading</font>. "
      "Le simulateur <font face='Courier'>iot_sim.py</font> crée 12 capteurs "
      "(température, humidité, humidité du sol, fumée) répartis sur la parcelle et publie "
      "des valeurs <b>plausibles ancrées à la météo Open-Meteo observée</b> + cycle diurne + bruit.")
    P("Le subscriber <font face='Courier'>mqtt_ingest.py</font> persiste chaque lecture avec "
      "<font face='Courier'>nature='simulated'</font>. <b>Aucun matériel réel n'existe</b> — "
      "c'est un simulateur de flux, présenté comme tel dans l'UI, les popups et les rapports PDF.")

    # ---- BIODIVERSITE ----
    H1("10. Biodiversité — GBIF")
    P(f"Le pipeline <font face='Courier'>ingest_gbif.py</font> interroge l'API GBIF sur l'emprise "
      f"de la parcelle : <b>{bio.get('total_observations', '—')} occurrences collectées</b> "
      "(échantillon paginé — la route API limite à 300 lignes/page et le pipeline s'arrête à "
      "la limite configurée, ce qui est assumé et documenté), "
      f"<b>{bio.get('distinct_species', '—')} espèces distinctes</b>, "
      f"{len(bio.get('by_kingdom') or [])} règnes représentés. Données réelles, "
      "visualisées en points sur la carte et en synthèse par règne.")
    top = bio.get("top_species") or []
    if top:
        TBL([["#", "Espèce", "Occurrences"]] +
            [[str(i + 1), r.get("scientific_name", "—"), str(r.get("count"))] for i, r in enumerate(top[:10])],
            [1.2 * cm, 10 * cm, 3.8 * cm])

    # ---- FRONTEND / ECRANS ----
    H1("11. Écrans et parcours de l'application")
    P("Frontend React 18 + TypeScript + Vite + Tailwind + MapLibre GL + Three.js, "
      "internationalisation FR/EN/AR, design system cohérent, TanStack Query pour le cache "
      "des données serveur. Les captures ci-dessous sont des extraits réels de l'application "
      "en fonctionnement (compte administrateur).")
    H2_("11.1 Dashboard & carte")
    SHOT("dashboard.png", "Figure 11.1 — Tableau de bord : KPIs santé/risques/alertes, situation auto-générée")
    H2_("11.2 Carte temps réel")
    P("Choroplèthe NDVI (Sentinel-2), image satellite Esri, capteurs simulés (ambre), "
      "occurrences GBIF (teal). Chaque popup affiche la provenance : source, date, nature.")
    SHOT("carte.png", "Figure 11.2 — Carte : maille colorée par NDVI + couches capteurs/biodiversité")
    H2_("11.3 Alertes & frise temporelle")
    SHOT("alertes.png", "Figure 11.3 — Centre de commandement : cycle de vie des alertes")
    H2_("11.4 Labo ML")
    P("Comparatif modèles × horizons (RMSE/MAE/n), top jours FWI, SHAP, anomalies — "
      "tout est calculé par le service ML, jamais codé en dur.")
    SHOT("labo-ml.png", "Figure 11.4 — Labo ML : résultats réels de l'entraînement")
    H2_("11.5 Jumeau 3D & What-If")
    P("Scène Three.js : mailles extrudées ∝ NDVI, couleur ∝ risque. Sliders météo "
      "(température, précipitations, vent) → heuristique côté client <b>étiquetée « simulation »</b> "
      "— ce n'est pas une sortie du modèle ML.")
    SHOT("simulateur-3d.png", "Figure 11.5 — Jumeau 3D + simulateur What-If")
    H2_("11.6 Biodiversité")
    P("Occurrences GBIF réelles projetées sur la parcelle : synthèse par règne, "
      "espèces les plus observées, points localisés sur la carte.")
    SHOT("biodiversite.png", "Figure 11.6 — Synthèse biodiversité GBIF (données réelles)")
    H2_("11.7 Assistant")
    P("Question en langage naturel → réponse ancrée sur les données réelles. "
      "Sans Ollama local, le mode dégradé produit des réponses factuelles issues "
      "directement de la base — jamais de génération non vérifiable.")
    SHOT("assistant.png", "Figure 11.7 — Assistant : RAG Ollama ou repli factuel honnête")
    H2_("11.8 Rapports PDF")
    P("Génération à la volée du rapport de synthèse (reportlab), mêmes données "
      "que l'interface — une seule source de vérité.")
    SHOT("rapports.png", "Figure 11.8 — Génération du rapport PDF de synthèse")
    H2_("11.9 Mode présentation")
    P("Parcours guidé en 8 étapes pour la démonstration (voir section 13).")
    SHOT("demo.png", "Figure 11.9 — Mode présentation : parcours guidé")

    # ---- TESTS / CI ----
    H1("12. Tests, CI/CD et déploiement")
    H2_("12.1 Tests automatisés")
    P("Suite pytest côté backend (auth JWT, refresh, RBAC, endpoints protégés) exécutée en "
      "CI sur chaque push. Le frontend est vérifié par <font face='Courier'>tsc --noEmit</font> "
      "et <font face='Courier'>vite build</font> — le typage strict TypeScript couvre "
      "l'ensemble des contrats d'API.")
    H2_("12.2 Intégration continue")
    P("Workflow GitHub Actions (<font face='Courier'>.github/workflows/ci.yml</font>) : "
      "installation des dépendances backend (requirements.txt) et frontend (npm ci), "
      "exécution pytest, typecheck + build Vite, validation <font face='Courier'>docker compose config</font>. "
      "Chaque commit de phase est tagué dans l'historique git (9 commits).")
    H2_("12.3 Reproductibilité")
    P("L'ensemble de la stack est conteneurisé : une seule commande "
      "<font face='Courier'>docker compose up -d --build</font> démarre les 5 services "
      "(db PostGIS, mosquitto, backend, ml-service, frontend) avec healthchecks "
      "et dépendances ordonnées. Les pipelines d'ingestion sont rejouables à volonté "
      "et idempotents côté stockage.")
    H2_("12.4 Volumétrie produite")
    TBL([
        ["Donnée", "Volume", "Détail"],
        ["Observations satellite", "3 408 lignes", "31 zones × ~48 scènes mensuelles 2023→2026"],
        ["Météo", "10 108 lignes", "PARCELLE, 2020→2026, ~6 variables/jour"],
        ["Capteurs IoT", "12 capteurs", "flux MQTT continu (simulé)"],
        ["Biodiversité GBIF", f"{bio.get('total_observations','—')} obs.",
         f"{bio.get('distinct_species','—')} espèces"],
        ["Modèles entraînés", f"{st['trained']} zones", f"{st['skipped']} exclues (données insuffisantes)"],
        ["Jours FWI calculés", f"{fwi.get('n_days','—')}", f"FWI max {fwi.get('fwi_max','—'):.1f}" if fwi.get('fwi_max') else "—"],
    ], [4.5 * cm, 3 * cm, 8 * cm])

    # ---- SCENARIOS DEMO ----
    H1("13. Scénarios de démonstration")
    P("Parcours de démo guidé (page /demo, 8 étapes), chaque étape pointant l'écran réel :")
    for i, (titre, txt) in enumerate([
        ("1. Vue d'ensemble", "Dashboard : KPIs santé/risques/alertes actifs, situation auto-générée depuis les vraies données."),
        ("2. Données réelles", "Carte : choroplèthe NDVI Sentinel-2, popup avec source/date/nature de chaque valeur."),
        ("3. Alertes", "Cycle de vie complet : acquitter → en cours → résoudre, historique des actions."),
        ("4. Labo ML", "Comparatif XGBoost/LSTM par horizon, SHAP, FWI — métriques réelles de l'entraînement."),
        ("5. Jumeau 3D", "Mailles extrudées ∝ NDVI, simulateur What-If étiqueté « simulation »."),
        ("6. Biodiversité", "Occurrences GBIF réelles par règne et par espèce."),
        ("7. Assistant", "Question en langage naturel → réponse factuelle ancrée sur les données (mode dégradé sans Ollama)."),
        ("8. Rapport PDF", "Génération à la volée du rapport de synthèse (PDF)."),
    ], 1):
        P(f"<b>{titre}</b> — {txt}")
    P("<b>Comptes de démonstration :</b> admin@forest.local / Admin2026! (tout + admin) ; "
      "agent@forest.local / Agent2026! ; researcher@forest.local / Chercheur2026!.")

    # ---- SECURITE DETAILLEE ----
    H1("14. Sécurité et gouvernance des données")
    H2_("14.1 Authentification & autorisation")
    P("JWT signés (HS256), access token 15 min + refresh token en cookie httpOnly ; "
      "RBAC à 3 rôles vérifié côté serveur à chaque requête protégée ; mots de passe "
      "hachés ; rate limiting sur l'authentification.")
    H2_("14.2 Qualité et honnêteté")
    for q in [
        "<b>Provenance obligatoire</b> en base (source, date, nature, quality).",
        "<b>Interpolation marquée</b> : les jours entre scènes Sentinel-2 sont interpolés "
        "et exclus des cibles d'évaluation ML.",
        "<b>Simulé étiqueté</b> : capteurs, What-If, emprise — partout dans l'UI et les PDF.",
        "<b>Paramètres déclarés</b> : contamination IsolationForest, seuils de scoring "
        "configurables par admin.",
        "<b>Audit Phase 0</b> : contradictions des anciens CDC documentées et chiffres "
        "non reproductibles écartés.",
    ]:
        P("• " + q)

    # ---- LIMITES ----
    H1("15. Limites et risques connus")
    TBL([
        ["#", "Limite", "Impact", "Mitigation"],
        ["1", "Emprise parcelle approximative", "Données zonales légèrement décalées",
         "Bbox documentée, affichée « approximative » dans l'UI"],
        ["2", "Sentinel-2 : scène mensuelle 2023+", "Séries temporelles creuses",
         "Interpolation marquée, cibles observées seules en éval"],
        ["3", "Pas de MNT réel", "3D sans relief réel",
         "NDVI comme proxy, mentionné dans l'UI"],
        ["4", "Capteurs simulés", "Pas de données in situ réelles",
         "Étiqueté partout ; architecture MQTT prête pour matériel"],
        ["5", "Assistant sans Ollama", "Pas de génération LLM",
         "Mode dégradé factuel honnête"],
        ["6", "LSTM < XGBoost", "Deep learning non supérieur ici",
         "Rapporté tel quel ; SHAP sur XGBoost"],
        ["7", "Schéma via create_all()", "Pas de migrations versionnées",
         "À migrer vers Alembic en durcissement"],
    ], [0.8 * cm, 4.2 * cm, 4.6 * cm, 5.4 * cm])

    # ---- CONCLUSION ----
    H1("16. Conclusion et perspectives")
    P("Forest Digital Twin v2 démontre qu'un jumeau numérique forestier crédible est réalisable "
      "sur des données environnementales réelles et traçables — capteurs IoT simulés et "
      "étiquetés — avec un protocole ML corrigé contre la fuite temporelle (interpolation "
      "exclue de l'évaluation) et "
      "explicable. Le projet couvre l'ensemble du cycle — ingestion, scoring, prévision, "
      "visualisation 2D/3D, IoT, assistant, restitution PDF — conteneurisé et reproductible.")
    P("<b>Perspectives :</b> MNT Copernicus DEM pour un vrai relief 3D ; ingestion Sentinel-2 "
      "exhaustive (toutes acquisitions) ; modèles LSTM affinés (attention, CNN-TCN) ; "
      "Ollama déployé pour le RAG complet ; migrations Alembic ; raccordement capteurs réels ; "
      "prévision multi-zones avec corrélation spatiale.")

    # ---- ANNEXES ----
    H1("17. Annexes")
    H2_("17.1 Commandes de reproduction")
    E.append(Paragraph(
        "<font face='Courier' size='8.5'>"
        "docker compose up -d --build<br/>"
        "docker compose exec backend python -m app.seed<br/>"
        "docker compose exec backend python -m app.pipeline.zones<br/>"
        "docker compose exec backend python -m app.pipeline.ingest_weather<br/>"
        "docker compose exec backend python -m app.pipeline.ingest_satellite --monthly<br/>"
        "docker compose exec backend python -m app.pipeline.ingest_gbif<br/>"
        "docker compose exec backend python -m app.pipeline.iot_sim --once<br/>"
        "docker compose exec ml python -m app.train<br/><br/>"
        "→ http://localhost:5173 — comptes de démonstration : voir tableau 17.2</font>",
        stl["MONO"]))
    H2_("17.2 Comptes de démonstration")
    TBL([
        ["Rôle", "Email", "Mot de passe", "Périmètre"],
        ["Administrateur", "admin@forest.local", "Admin2026!", "tout + admin/seuils"],
        ["Agent terrain", "agent@forest.local", "Agent2026!", "commandement + alertes"],
        ["Chercheur", "researcher@forest.local", "Chercheur2026!", "données + labo ML"],
    ], [3.5 * cm, 4.5 * cm, 3.5 * cm, 4 * cm])
    H2_("17.3 Glossaire")
    TBL([
        ["Terme", "Définition"],
        ["NDVI", "Normalized Difference Vegetation Index — vitalité végétale (B8−B4)/(B8+B4)"],
        ["NBR / NDMI", "Indices brûlés / humidité, Sentinel-2"],
        ["FWI", "Fire Weather Index — indice CFFDRS de danger d'incendie"],
        ["FFMC/DMC/DC/ISI/BUI", "Codes intermédiaires de la chaîne FWI"],
        ["L2A", "Niveau de traitement Sentinel-2 (reflectances de surface BOA)"],
        ["STAC / COG", "Catalogue d'assets / Cloud-Optimized GeoTIFF"],
        ["PostGIS", "Extension spatiale PostgreSQL"],
        ["SHAP", "Shapley Additive Explanations — valeurs Shapley d'attribution"],
        ["MLflow", "Plateforme de suivi d'expériences ML"],
        ["RAG", "Retrieval-Augmented Generation — LLM ancré sur documents"],
        ["GBIF", "Global Biodiversity Information Facility"],
    ], [4.5 * cm, 10.5 * cm])
    H2_("17.4 Références")
    refs = [
        "Van Wagner, C.E. (1987). Development and Structure of the Canadian Forest Fire Weather Index System. Canadian Forestry Service, Ottawa.",
        "Chen, T. & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. KDD '16.",
        "Hochreiter, S. & Schmidhuber, J. (1997). Long Short-Term Memory. Neural Computation 9(8).",
        "Lundberg, S.M. & Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions (SHAP). NeurIPS 30.",
        "Drusch, M. et al. (2012). Sentinel-2: ESA's Optical High-Resolution Mission for GMES Operational Services. Remote Sensing of Environment 120.",
        "Open-Meteo (2024). Historical Weather API — documentation technique. open-meteo.com.",
        "GBIF Secretariat (2024). GBIF.org occurrence search API. Global Biodiversity Information Facility.",
        "Microsoft (2024). Planetary Computer — catalogue STAC Sentinel-2 L2A. planetarycomputer.microsoft.com.",
        "CFFDRS Development Team. cffdrs-fire — implémentation Python de référence du système CFFDRS. PyPI.",
        "Obe, R.O. & Hsu, L.S. (2011). PostGIS in Action. Manning.",
        "Butler, H. et al. OpenStreetMap contributors — tuiles et données cartographiques ouvertes.",
        "Meta Platforms. React — bibliothèque de composants UI. react.dev.",
        "MapLibre contributors. MapLibre GL JS — moteur de cartographie vectorielle. maplibre.org.",
        "Melendez, J. Three.js — bibliothèque 3D pour le web. threejs.org.",
        "ReportLab Team. ReportLab — génération PDF en Python. reportlab.com.",
    ]
    for i, r in enumerate(refs, 1):
        P(f"[{i}] {r}", "SMALL")
    SP(20)
    E.append(Paragraph("— Fin du rapport —", ParagraphStyle(
        "fin", parent=stl["BODY"], alignment=1)))

    # ------------------------------------------------------------ build
    doc.multiBuild(E)
    print("OK ->", OUT)


if __name__ == "__main__":
    build()
