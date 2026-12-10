import { useTranslation } from "react-i18next";

import { PageShell } from "../components/States";

/** Generic placeholder for routes whose phase hasn't landed yet. */
export default function PlaceholderPage({ titleKey }: { titleKey: string }) {
  const { t } = useTranslation();
  return (
    <PageShell title={t(titleKey)}>
      <p className="text-sm text-text-muted">
        {t("dashboard.noData")} — module en cours de réalisation.
      </p>
    </PageShell>
  );
}
