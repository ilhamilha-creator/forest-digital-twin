import { useTranslation } from "react-i18next";

import { EmptyState, PageShell } from "../components/States";

/**
 * Phase 1 placeholder — KPI cards wired to /api/v1/command-center in Phase 3.
 * No invented values: empty states until real data lands.
 */
const KPIS = ["health", "fireRisk", "droughtRisk", "activeAlerts"] as const;

export default function DashboardPage() {
  const { t } = useTranslation();

  return (
    <PageShell title={t("dashboard.title")}>
      <section>
        <h2 className="mb-2 text-sm font-medium text-text-muted">
          {t("dashboard.situation")}
        </h2>
        <EmptyState />
      </section>

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {KPIS.map((k) => (
          <div
            key={k}
            className="rounded-lg border border-border bg-surface p-4"
          >
            <div className="text-xs text-text-muted">{t(`dashboard.kpi.${k}`)}</div>
            <div className="tnum mt-1 text-2xl font-semibold text-text-muted">—</div>
          </div>
        ))}
      </section>

      <section>
        <h2 className="mb-2 text-sm font-medium text-text-muted">
          {t("dashboard.zonesByPriority")}
        </h2>
        <EmptyState />
      </section>
    </PageShell>
  );
}
