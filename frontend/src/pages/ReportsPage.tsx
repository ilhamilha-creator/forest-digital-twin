import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";
import { getAccessToken } from "../lib/api";

/** Phase 7 — téléchargement du rapport PDF de synthèse. */
export default function ReportsPage() {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const download = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/v1/reports/summary.pdf", {
        headers: { Authorization: `Bearer ${getAccessToken()}` },
        credentials: "include",
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "rapport-parcelle-nord-rif.pdf";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError("Impossible de générer le rapport.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="h-full overflow-y-auto p-6">
      <h1 className="mb-1 text-xl font-semibold">{t("nav.reports")}</h1>
      <p className="mb-6 max-w-2xl text-sm text-text-muted">
        Rapport PDF de synthèse : KPIs du command center, alertes actives,
        top jours FWI, compteurs biodiversité GBIF. Contenu 100 % issu des
        données réelles + simulées étiquetées.
      </p>

      <div className="max-w-xl rounded-lg border border-border bg-surface p-6">
        <h2 className="mb-2 text-sm font-semibold">Synthèse Parcelle Nord-Rif A1</h2>
        <ul className="mb-4 list-inside list-disc space-y-1 text-sm text-text-muted">
          <li>Indicateurs clés (santé, risques, alertes)</li>
          <li>Top 10 jours critiques FWI (CFFDRS)</li>
          <li>Observations biodiversité GBIF</li>
          <li>Mention explicite des données simulées</li>
        </ul>
        <button
          onClick={download}
          disabled={busy}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg disabled:opacity-50"
        >
          {busy ? "Génération…" : "Télécharger le PDF"}
        </button>
        {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
      </div>
    </div>
  );
}
