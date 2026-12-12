import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";
import { useAuthStore } from "../lib/authStore";
import { useAlerts, type AlertItem } from "../lib/queries";
import { EmptyState, PageShell } from "../components/States";

const SEVERITY_COLOR: Record<string, string> = {
  warning: "var(--risk-moderate)",
  high: "var(--risk-high)",
  critical: "var(--risk-critical)",
};

const NEXT_ACTIONS: Record<string, { label: string; to: string }[]> = {
  new: [
    { label: "Prise en charge", to: "acknowledged" },
    { label: "Fausse alerte", to: "false_positive" },
  ],
  acknowledged: [
    { label: "En intervention", to: "in_progress" },
    { label: "Fausse alerte", to: "false_positive" },
  ],
  in_progress: [
    { label: "Résolue", to: "resolved" },
    { label: "Fausse alerte", to: "false_positive" },
  ],
};

export default function AlertsPage() {
  const { t } = useTranslation();
  const [filter, setFilter] = useState<string | undefined>("new");
  const alertsQuery = useAlerts(filter);
  const qc = useQueryClient();
  const user = useAuthStore((s) => s.user);
  const canAct = user?.roles.includes("admin") || user?.roles.includes("agent");

  const transition = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.post(`/alerts/${id}/transition`, {
        status,
        actor: user?.email ?? "unknown",
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["alerts"] }),
  });

  const alerts = alertsQuery.data ?? [];

  return (
    <PageShell title={t("nav.alerts")}>
      <div className="flex gap-2">
        {[undefined, "new", "acknowledged", "in_progress", "resolved", "false_positive"].map(
          (s) => (
            <button
              key={s ?? "all"}
              onClick={() => setFilter(s)}
              className={`rounded-md px-3 py-1 text-xs ${
                filter === s
                  ? "bg-accent/15 text-accent"
                  : "text-text-muted hover:bg-surface-raised"
              }`}
            >
              {s ? s.replace("_", " ") : "toutes"}
            </button>
          ),
        )}
      </div>

      {alertsQuery.isLoading ? (
        <EmptyState message="Chargement…" />
      ) : alerts.length === 0 ? (
        <EmptyState />
      ) : (
        <ul className="space-y-3">
          {alerts.map((a) => (
            <AlertCard
              key={a.id}
              alert={a}
              canAct={!!canAct}
              onTransition={(status) => transition.mutate({ id: a.id, status })}
            />
          ))}
        </ul>
      )}
    </PageShell>
  );
}

function AlertCard({
  alert,
  canAct,
  onTransition,
}: {
  alert: AlertItem;
  canAct: boolean;
  onTransition: (status: string) => void;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const actions = NEXT_ACTIONS[alert.status] ?? [];
  const ex = alert.explanation ?? {};

  return (
    <li className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start gap-3">
        <span
          className="mt-1 inline-block h-3 w-3 shrink-0 rounded-full"
          style={{ background: SEVERITY_COLOR[alert.severity] ?? "gray" }}
          title={alert.severity}
        />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold">{alert.title}</span>
            <span className="rounded bg-surface-raised px-1.5 py-0.5 text-[10px] uppercase text-text-muted">
              {alert.zone_code ?? "—"}
            </span>
            <span className="rounded bg-surface-raised px-1.5 py-0.5 text-[10px] text-text-muted">
              {alert.status.replace("_", " ")}
            </span>
          </div>
          <div className="mt-1 text-xs text-text-muted">
            {alert.triggered_at?.slice(0, 10)} · type {alert.type}
            {ex.nature ? ` · données ${t(`dataNature.${ex.nature}`)}` : ""}
          </div>
        </div>
        <button
          onClick={() => setOpen((o) => !o)}
          className="text-xs text-accent hover:underline"
        >
          {open ? "réduire" : "expliquer"}
        </button>
      </div>

      {open && (
        <div className="mt-3 rounded-md border border-border bg-bg p-3 text-xs">
          <div className="mb-1 font-medium text-text-muted">Déclenchement</div>
          {ex.values && (
            <div className="mb-2">
              <div className="text-text-muted">Valeurs :</div>
              <ul className="tnum ms-3 list-disc">
                {Object.entries(ex.values).map(([k, v]) => (
                  <li key={k}>
                    {k} = {typeof v === "number" ? v.toFixed(2) : v}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {ex.scores && (
            <div className="mb-2">
              <div className="text-text-muted">Scores :</div>
              <ul className="tnum ms-3 list-disc">
                {Object.entries(ex.scores).map(([k, v]) => (
                  <li key={k}>
                    {k} = {typeof v === "number" ? v.toFixed(1) : v}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="text-text-muted">
            Source : règles de scoring sur métriques observées (Sentinel-2 / Open-Meteo).
          </div>
        </div>
      )}

      {canAct && actions.length > 0 && (
        <div className="mt-3 flex gap-2">
          {actions.map((act) => (
            <button
              key={act.to}
              onClick={() => onTransition(act.to)}
              className="rounded-md border border-border px-3 py-1 text-xs text-text hover:bg-surface-raised"
            >
              {act.label}
            </button>
          ))}
        </div>
      )}
    </li>
  );
}
