import { useTranslation } from "react-i18next";

import type { ReactNode } from "react";

/** Honest empty state — never show invented metrics. */
export function EmptyState({ message }: { message?: string }) {
  const { t } = useTranslation();
  return (
    <div className="flex h-full min-h-40 flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border p-6 text-center text-sm text-text-muted">
      <span>{message ?? t("dashboard.noData")}</span>
    </div>
  );
}

export function PageShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex h-full flex-col gap-4 overflow-auto p-4">
      <h1 className="text-lg font-semibold">{title}</h1>
      {children}
    </div>
  );
}
