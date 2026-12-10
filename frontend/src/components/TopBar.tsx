import {
  Bell,
  Languages,
  LogOut,
  Menu,
  Moon,
  Search,
  Sun,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { logout } from "../lib/api";
import { useAuthStore } from "../lib/authStore";

const LANGS = ["fr", "en", "ar"] as const;

export default function TopBar({ onMenu }: { onMenu?: () => void }) {
  const { t, i18n } = useTranslation();
  const user = useAuthStore((s) => s.user);
  const setUser = useAuthStore((s) => s.setUser);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [online, setOnline] = useState(navigator.onLine);

  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const cycleTheme = () => setTheme((t) => (t === "dark" ? "light" : "dark"));
  const cycleLang = () => {
    const idx = LANGS.indexOf(i18n.language as (typeof LANGS)[number]);
    void i18n.changeLanguage(LANGS[(idx + 1) % LANGS.length]);
  };

  return (
    <header
      className="flex h-14 items-center gap-3 border-b border-border bg-surface px-4"
      style={{ height: "var(--topbar-height)" }}
    >
      <button
        className="rounded-md p-2 text-text-muted hover:bg-surface-raised lg:hidden"
        onClick={onMenu}
        aria-label="menu"
      >
        <Menu size={20} />
      </button>

      <div className="flex items-center gap-2 text-sm">
        <span
          className={`inline-block h-2 w-2 rounded-full ${
            online ? "bg-risk-low" : "bg-risk-critical"
          }`}
        />
        <span className="text-text-muted">
          {t("topbar.dataFreshness")}:{" "}
          {online ? t("topbar.fresh") : t("topbar.offline")}
        </span>
      </div>

      <div className="mx-auto hidden w-full max-w-md items-center gap-2 rounded-md border border-border bg-bg px-3 py-1.5 text-sm text-text-muted sm:flex">
        <Search size={16} />
        <span>{t("topbar.search")}</span>
        <kbd className="ml-auto rounded border border-border px-1 text-xs">Ctrl K</kbd>
      </div>

      <div className="ms-auto flex items-center gap-1">
        <button
          onClick={cycleLang}
          className="rounded-md p-2 text-text-muted hover:bg-surface-raised"
          aria-label="language"
          title={i18n.language}
        >
          <Languages size={18} />
        </button>
        <button
          onClick={cycleTheme}
          className="rounded-md p-2 text-text-muted hover:bg-surface-raised"
          aria-label="theme"
        >
          {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
        </button>
        <button
          className="relative rounded-md p-2 text-text-muted hover:bg-surface-raised"
          aria-label={t("topbar.notifications")}
        >
          <Bell size={18} />
        </button>
        {user && (
          <div className="ms-2 flex items-center gap-2">
            <span className="hidden text-sm text-text-muted sm:inline">
              {user.display_name}
            </span>
            <button
              onClick={async () => {
                await logout();
                setUser(null);
                window.location.href = "/login";
              }}
              className="rounded-md p-2 text-text-muted hover:bg-surface-raised"
              aria-label={t("auth.logout")}
            >
              <LogOut size={18} />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
