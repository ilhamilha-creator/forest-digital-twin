"""Assistant RAG-lite (Phase 7).

POST /api/v1/assistant/ask {"question": "..."}

- Si Ollama est joignable (OLLAMA_URL, défaut http://localhost:11434) :
  réponse générée avec un contexte injecté (docs projet + KPIs réels DB).
- Sinon : mode dégradé honnête — réponses factuelles extraites des données
  réelles (KPIs, FWI, GBIF) sans LLM, avec mention "mode dégradé".
"""

import os
import re
from pathlib import Path

import requests
from flask import Blueprint, jsonify, request

bp = Blueprint("assistant", __name__, url_prefix="/api/v1/assistant")

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "mistral")
DOCS_DIR = Path(os.environ.get("DOCS_DIR", "/docs"))


def _live_context() -> str:
    """KPIs réels injectés dans le prompt — jamais de chiffres inventés."""
    try:
        from app.api.reports import _command_center, _ml_results

        cc = _command_center() or {}
        ml = _ml_results() or {}
        fwi = ml.get("fwi") or {}
        return (
            f"KPIs: {cc.get('kpis')}\n"
            f"FWI: max={fwi.get('fwi_max')}, jours={fwi.get('n_days')}\n"
        )
    except Exception as e:
        return f"contexte indisponible: {e}"


def _docs_context(question: str, max_chars=4000) -> str:
    """Extrait des docs projet pertinents (similarité par mots-clés simple)."""
    if not DOCS_DIR.exists():
        return ""
    qwords = set(re.findall(r"[a-zàâäéèêëîïôöùûüç]{4,}", question.lower()))
    chunks = []
    for p in DOCS_DIR.glob("*.txt"):
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        # score = recouvrement de mots
        score = len(qwords & set(re.findall(r"[a-zàâäéèêëîïôöùûüç]{4,}", text.lower())))
        if score:
            chunks.append((score, f"--- {p.name} ---\n{text[:2000]}"))
    chunks.sort(key=lambda x: -x[0])
    out, total = [], 0
    for _, c in chunks:
        if total + len(c) > max_chars:
            break
        out.append(c)
        total += len(c)
    return "\n".join(out)


def _degraded_answer(question: str) -> dict:
    """Réponses factuelles depuis les données réelles — pas de LLM."""
    q = question.lower()
    try:
        from app.api.reports import _command_center, _ml_results

        cc = _command_center() or {}
        kpis = cc.get("kpis", {})
        ml = _ml_results() or {}
        fwi = ml.get("fwi") or {}
        parts = []
        if any(w in q for w in ["santé", "sante", "health", "état", "etat"]):
            parts.append(f"Score de santé moyen des zones : {kpis.get('health_score')}/100.")
        if any(w in q for w in ["feu", "fire", "incendie", "fwi", "risque"]):
            parts.append(
                f"Risque incendie max : {kpis.get('fire_risk_max')}. "
                f"FWI CFFDRS : max {fwi.get('fwi_max')}, moyenne {fwi.get('fwi_mean')}, "
                f"sur {fwi.get('n_days')} jours de données météo réelles."
            )
        if any(w in q for w in ["alerte", "alert"]):
            parts.append(f"Alertes actives : {kpis.get('active_alerts')}.")
        if any(w in q for w in ["capteur", "capteurs", "iot", "simul"]):
            parts.append(
                "Les capteurs IoT sont SIMULÉS (jamais de matériel réel). "
                "Ils publient des valeurs plausibles ancrées à la météo Open-Meteo observée."
            )
        if any(w in q for w in ["ndvi", "végétation", "vegetation", "satellite"]):
            parts.append(
                "NDVI calculé depuis Sentinel-2 L2A (Microsoft Planetary Computer), "
                "scènes mensuelles 2023-2026, stats zonales par maille."
            )
        if parts:
            return {
                "answer": " ".join(parts),
                "mode": "degraded",
                "note": "Ollama non joignable — réponses factuelles issues des données réelles uniquement.",
            }
        return {
            "answer": (
                "Je suis en mode dégradé (Ollama non configuré). Je peux répondre sur : "
                "santé des zones, risque incendie/FWI, alertes, capteurs simulés, NDVI/satellite."
            ),
            "mode": "degraded",
        }
    except Exception as e:
        return {"answer": f"Erreur contexte: {e}", "mode": "degraded"}


@bp.post("/ask")
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "question_required"}), 400
    if len(question) > 2000:
        return jsonify({"error": "question_too_long"}), 400

    # 1) tenter Ollama
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        if r.ok:
            prompt = (
                "Tu es l'assistant du jumeau numérique forestier (Parcelle Nord-Rif A1, Rif, Maroc). "
                "Réponds en français, en citant la provenance des données.\n\n"
                f"Contexte données:\n{_live_context()}\n\n"
                f"Documents:\n{_docs_context(question)}\n\n"
                f"Question: {question}"
            )
            gen = requests.post(
                f"{OLLAMA_URL}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
                timeout=120,
            )
            if gen.ok:
                return jsonify(
                    {
                        "answer": gen.json().get("response", ""),
                        "mode": "ollama",
                        "model": OLLAMA_MODEL,
                    }
                )
    except requests.RequestException:
        pass

    # 2) mode dégradé
    return jsonify(_degraded_answer(question))
