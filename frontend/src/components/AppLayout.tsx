import { useState } from "react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Outlet } from "react-router-dom";

import Sidebar from "./Sidebar";
import Timeline from "./Timeline";
import TopBar from "./TopBar";

export default function AppLayout() {
  const { t } = useTranslation();
  const [navOpen, setNavOpen] = useState(false);

  return (
    <div className="flex h-full flex-col">
      <TopBar onMenu={() => setNavOpen(true)} />
      <div className="flex min-h-0 flex-1">
        <Sidebar open={navOpen} onClose={() => setNavOpen(false)} />
        <main
          className="min-w-0 flex-1 lg:ms-16"
          style={{ marginInlineStart: "var(--sidebar-width)" }}
        >
          <Outlet />
        </main>
      </div>
      <Timeline />
      {/* sr-only live region for future notifications */}
      <div className="sr-only" aria-live="polite">
        {t("app.name")}
      </div>
    </div>
  );
}
