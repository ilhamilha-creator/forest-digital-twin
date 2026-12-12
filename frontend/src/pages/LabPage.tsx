import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";

/** Phase 4 — résultats du service ML (modèles vs références, FWI, SHAP). */

interface HorizonMetric {
  rmse: number | null;
  mae: number | null;
  n: number;
}

interface ZoneResult {
  zone: string;
  skipped?: string;
  n_train?: number;
  n_test?: number;
  models?: {
    persistence?: { horizons: Record<string, HorizonMetric>; note?: string };
    seasonal_naive?: { horizons: Record<string, HorizonMetric> };
    xgboost?: {
      horizons: Record<string, HorizonMetric>;
      recursive?: Record<string, HorizonMetric>;
      shap_top?: { feature: string; importance: number }[];
      shap_error?: string;
      val_rmse?: number;
      error?: string;
    };
    lstm?: {
      horizons: Record<string, HorizonMetric>;
      error?: string;
    };
  };
  anomalies?: {
    method?: string;
    contamination_param?: number;
    note?: string;
    count?: number;
    dates?: string[];
    error?: string;
  };
}

interface MlResults {
  model_comparison: Record<string, ZoneResult> | null;
  fwi: {
    n_days?: number;
    fwi_max?: number;
    fwi_mean?: number;
    top_days?: { date: string; fwi: number; isi: number; bui: number }[];
    method?: string;
    startup?: Record<string, unknown>;
    error?: string;
  } | null;
}

function useMlResults() {
  return useQuery({
    queryKey: ["ml-results"],
    queryFn: () => api.get<MlResults>("/ml/results"),
    staleTime: 300_000,
    retry: false,
  });
}

function fmt(v: number | null | undefined) {
  return v == null ? "—" : v.toFixed(4);
}

export default function LabPage() {
  const { t } = useTranslation();
  const q = useMlResults();
  const d = q.data;

  return (
    <div className="h-full overflow-y-auto p-6">
      <h1 className="mb-1 text-xl font-semibold">{t("nav.lab")}</h1>
      <p className="mb-6 text-sm text-text-muted">
        Comparaison honnête : persistance / naïf saisonnier / XGBoost / LSTM —
        split chronologique, RMSE & MAE sur cibles observées uniquement.
      </p>

      {q.isLoading && <p className="text-sm text-text-muted">Chargement…</p>}
      {q.isError && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4 text-sm">
          Service ML injoignable ou aucun résultat. Lancez{" "}
          <code className="rounded bg-bg px-1">python -m app.train</code> dans ml-service.
        </div>
      )}

      {d?.fwi && !d.fwi.error && (
        <section className="mb-6 rounded-lg border border-border bg-surface p-4">
          <h2 className="mb-2 text-sm font-semibold">
            Indice de danger d'incendie — FWI (CFFDRS)
          </h2>
          <p className="mb-3 text-xs text-text-muted">
            {d.fwi.method} · {d.fwi.n_days} jours · FWI max {fmt(d.fwi.fwi_max)} ·
            moyenne {fmt(d.fwi.fwi_mean)}
          </p>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-start text-xs text-text-muted">
                <th className="py-1 text-start">Date</th>
                <th className="text-end">FWI</th>
                <th className="text-end">ISI</th>
                <th className="text-end">BUI</th>
              </tr>
            </thead>
            <tbody>
              {(d.fwi.top_days ?? []).slice(0, 10).map((r) => (
                <tr key={r.date} className="border-t border-border/50">
                  <td className="py-1">{r.date}</td>
                  <td className="text-end font-mono">{fmt(r.fwi)}</td>
                  <td className="text-end font-mono">{fmt(r.isi)}</td>
                  <td className="text-end font-mono">{fmt(r.bui)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {d?.model_comparison && (
        <section className="space-y-4">
          {Object.entries(d.model_comparison).map(([zone, res]) => (
            <div key={zone} className="rounded-lg border border-border bg-surface p-4">
              <h2 className="mb-2 text-sm font-semibold">
                Zone {zone}
                {res.n_test != null && (
                  <span className="ms-2 text-xs font-normal text-text-muted">
                    {res.n_train} train / {res.n_test} test
                  </span>
                )}
              </h2>
              {res.skipped && <p className="text-xs text-text-muted">{res.skipped}</p>}
              {res.models && (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-xs text-text-muted">
                      <th className="py-1 text-start">Modèle</th>
                      <th className="text-end">Horizon</th>
                      <th className="text-end">RMSE</th>
                      <th className="text-end">MAE</th>
                      <th className="text-end">n</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(["persistence", "seasonal_naive", "xgboost", "lstm"] as const).map((m) => {
                      const mod = res.models?.[m] as
                        | {
                            horizons?: Record<string, HorizonMetric>;
                            recursive?: Record<string, HorizonMetric>;
                            error?: string;
                          }
                        | undefined;
                      if (!mod || mod.error) {
                        return (
                          <tr key={m} className="border-t border-border/50">
                            <td className="py-1">{m}</td>
                            <td colSpan={4} className="text-end text-xs text-text-muted">
                              {mod?.error ?? "—"}
                            </td>
                          </tr>
                        );
                      }
                      const horizons: Record<string, HorizonMetric> =
                        (m === "xgboost" ? mod.recursive : undefined) ??
                        mod.horizons ??
                        {};
                      const entries = Object.entries(horizons).slice(0, 7);
                      return entries.map(([h, met], i) => (
                        <tr key={`${m}-${h}`} className="border-t border-border/50">
                          {i === 0 && (
                            <td className="py-1" rowSpan={entries.length}>
                              {m}
                            </td>
                          )}
                          <td className="text-end font-mono text-xs">{h}</td>
                          <td className="text-end font-mono">{fmt(met.rmse)}</td>
                          <td className="text-end font-mono">{fmt(met.mae)}</td>
                          <td className="text-end text-xs text-text-muted">{met.n}</td>
                        </tr>
                      ));
                    })}
                  </tbody>
                </table>
              )}
              {res.models?.xgboost?.shap_top && (
                <p className="mt-2 text-xs text-text-muted">
                  SHAP top :{" "}
                  {res.models.xgboost.shap_top
                    .slice(0, 5)
                    .map((s) => `${s.feature} (${s.importance.toFixed(3)})`)
                    .join(" · ")}
                </p>
              )}
              {res.anomalies && !res.anomalies.error && (
                <p className="mt-1 text-xs text-text-muted">
                  Anomalies IsolationForest : {res.anomalies.count} (
                  {res.anomalies.contamination_param} = paramètre, pas un constat) —{" "}
                  {res.anomalies.dates?.slice(0, 5).join(", ")}
                </p>
              )}
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
