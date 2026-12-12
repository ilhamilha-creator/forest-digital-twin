import { useTranslation } from "react-i18next";

import { EmptyState, PageShell } from "../components/States";
import { useCommandCenter, useZonesGeoJSON, useLatestMetrics } from "../lib/queries";

const RISK_COLOR: Record<string, string> = {
  low: "var(--risk-low)",
  moderate: "var(--risk-moderate)",
  high: "var(--risk-high)",
  critical: "var(--risk-critical)",
};

/**
 * Command center — real data from /api/v1/command-center.
 * KPIs stay "—" until scoring engine has run (honest empty states).
 */
export default function DashboardPage() {
  const { t } = useTranslation();
  const cc = useCommandCenter();
  const zonesQuery = useZonesGeoJSON();
  const metricsQuery = useLatestMetrics();

  const kpis = cc.data?.kpis;
  const situation = cc.data?.situation;
  const priorityZones = cc.data?.zones_by_priority ?? [];

  const zones = (zonesQuery.data?.features ?? []).filter(
    (f) => f.properties.code !== "PARCELLE",
  );
  const ndviByZone = new Map(
    (metricsQuery.data ?? [])
      .filter((m) => m.metric === "ndvi")
      .map((m) => [m.zone_id, m]),
  );

  const hasScores = priorityZones.length > 0;

  return (
    <PageShell title={t("dashboard.title")}>
      <section>
        <h2 className="mb-2 text-sm font-medium text-text-muted">
          {t("dashboard.situation")}
        </h2>
        {situation?.text ? (
          <div className="rounded-lg border border-border bg-surface p-4 text-sm">
            {situation.text}
            <div className="mt-1 text-xs text-text-muted">
              généré par règles · {situation.as_of ?? cc.data?.as_of} ·{" "}
              {t("dataNature.observed")}
            </div>
          </div>
        ) : (
          <EmptyState />
        )}
      </section>

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {(
          [
            ["health", kpis?.health_score],
            ["fireRisk", kpis?.fire_risk_max],
            ["droughtRisk", kpis?.drought_risk_max],
            ["activeAlerts", kpis?.active_alerts],
          ] as const
        ).map(([k, v]) => (
          <div key={k} className="rounded-lg border border-border bg-surface p-4">
            <div className="text-xs text-text-muted">{t(`dashboard.kpi.${k}`)}</div>
            <div className="tnum mt-1 text-2xl font-semibold">
              {v != null ? (k === "health" ? v.toFixed(0) : v) : "—"}
            </div>
          </div>
        ))}
      </section>

      <section>
        <h2 className="mb-2 text-sm font-medium text-text-muted">
          {t("dashboard.zonesByPriority")}
        </h2>
        {!hasScores ? (
          zones.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="overflow-hidden rounded-lg border border-border bg-surface">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-text-muted">
                    <th className="px-3 py-2 text-start">Zone</th>
                    <th className="px-3 py-2 text-start">Surface</th>
                    <th className="px-3 py-2 text-start">NDVI</th>
                    <th className="px-3 py-2 text-start">Date</th>
                    <th className="px-3 py-2 text-start">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {zones.map((z) => {
                    const ndvi = ndviByZone.get(z.properties.id);
                    return (
                      <tr key={z.properties.id} className="border-b border-border/50">
                        <td className="px-3 py-2 font-medium">
                          {z.properties.code} — {z.properties.name}
                        </td>
                        <td className="tnum px-3 py-2">
                          {z.properties.area_ha != null
                            ? `${z.properties.area_ha.toFixed(1)} ha`
                            : "—"}
                        </td>
                        <td className="tnum px-3 py-2">
                          {ndvi ? ndvi.value.toFixed(3) : "—"}
                        </td>
                        <td className="px-3 py-2 text-text-muted">
                          {ndvi?.date ?? "—"}
                        </td>
                        <td className="px-3 py-2 text-xs text-text-muted">
                          {ndvi
                            ? `${ndvi.source} · ${t(`dataNature.${ndvi.nature}`)}`
                            : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        ) : (
          <div className="overflow-hidden rounded-lg border border-border bg-surface">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-text-muted">
                  <th className="px-3 py-2 text-start">Zone</th>
                  <th className="px-3 py-2 text-start">Risque</th>
                  <th className="px-3 py-2 text-start">Feu</th>
                  <th className="px-3 py-2 text-start">Sécheresse</th>
                  <th className="px-3 py-2 text-start">Santé</th>
                </tr>
              </thead>
              <tbody>
                {priorityZones.map((z) => (
                  <tr key={z.zone_id} className="border-b border-border/50">
                    <td className="px-3 py-2 font-medium">
                      {z.code} — {z.name}
                    </td>
                    <td className="px-3 py-2">
                      <span
                        className="inline-flex items-center gap-1.5 rounded px-1.5 py-0.5 text-xs"
                        style={{
                          color: RISK_COLOR[z.risk_level ?? "low"],
                          background: "var(--surface-raised)",
                        }}
                      >
                        <span
                          className="inline-block h-2 w-2 rounded-full"
                          style={{ background: RISK_COLOR[z.risk_level ?? "low"] }}
                        />
                        {t(`risk.${z.risk_level ?? "low"}`)}
                      </span>
                    </td>
                    <td className="tnum px-3 py-2">{z.risk_fire?.toFixed(0) ?? "—"}</td>
                    <td className="tnum px-3 py-2">
                      {z.risk_drought?.toFixed(0) ?? "—"}
                    </td>
                    <td className="tnum px-3 py-2">{z.health_score?.toFixed(0) ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </PageShell>
  );
}
