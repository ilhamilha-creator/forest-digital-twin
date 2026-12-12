import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

/** Phase 7 — mode présentation : parcours guidé de 5 minutes. */
const STEPS = [
  {
    route: "/",
    title: "1. Tableau de bord",
    text: "Vue d'ensemble : santé des zones, risques, alertes actives — tout est sourcé.",
  },
  {
    route: "/map",
    title: "2. Carte & frise temporelle",
    text: "Choroplèthe NDVI Sentinel-2 réelle, couches capteurs (simulés) et biodiversité GBIF.",
  },
  {
    route: "/alerts",
    title: "3. Centre de commandement",
    text: "Cycle de vie des alertes : acquittement, intervention, résolution — traçabilité complète.",
  },
  {
    route: "/lab",
    title: "4. Labo ML",
    text: "Comparaison honnête persistance / naïf / XGBoost / LSTM, FWI CFFDRS, SHAP, anomalies.",
  },
  {
    route: "/simulator",
    title: "5. Jumeau 3D & What-If",
    text: "Milles extrudées ∝ NDVI, simulateur météo heuristique clairement étiqueté.",
  },
  {
    route: "/biodiversity",
    title: "6. Biodiversité",
    text: "1500 occurrences GBIF réelles dans l'emprise de la parcelle.",
  },
  {
    route: "/assistant",
    title: "7. Assistant",
    text: "RAG sur docs + données réelles ; mode dégradé si Ollama absent.",
  },
  {
    route: "/reports",
    title: "8. Rapport PDF",
    text: "Synthèse exportable en une clic.",
  },
];

export default function DemoPage() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const [idx, setIdx] = useState(0);
  const step = STEPS[idx];

  return (
    <div className="flex h-full flex-col items-center justify-center p-8">
      <div className="w-full max-w-lg rounded-xl border border-border bg-surface p-8 text-center">
        <div className="mb-2 text-xs uppercase tracking-widest text-text-muted">
          Mode présentation — parcours ~5 min
        </div>
        <h1 className="mb-3 text-2xl font-bold">{step.title}</h1>
        <p className="mb-6 text-sm text-text-muted">{step.text}</p>
        <div className="mb-6 flex justify-center gap-1.5">
          {STEPS.map((_, i) => (
            <button
              key={i}
              onClick={() => setIdx(i)}
              className={`h-1.5 w-6 rounded-full ${i === idx ? "bg-accent" : "bg-border"}`}
            />
          ))}
        </div>
        <div className="flex justify-center gap-3">
          <button
            onClick={() => nav(step.route)}
            className="rounded-lg bg-accent px-5 py-2 text-sm font-medium text-bg"
          >
            Ouvrir l'écran
          </button>
          {idx < STEPS.length - 1 ? (
            <button
              onClick={() => setIdx(idx + 1)}
              className="rounded-lg border border-border px-5 py-2 text-sm"
            >
              Étape suivante →
            </button>
          ) : (
            <button
              onClick={() => setIdx(0)}
              className="rounded-lg border border-border px-5 py-2 text-sm"
            >
              Recommencer
            </button>
          )}
        </div>
      </div>
      <p className="mt-4 text-xs text-text-muted">
        {t("nav.demo")} — toutes les données affichent leur provenance.
      </p>
    </div>
  );
}
