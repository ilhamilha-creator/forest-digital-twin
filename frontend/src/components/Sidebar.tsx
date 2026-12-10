import {
  FlaskConical,
  LayoutDashboard,
  Map as MapIcon,
  Presentation,
  Sprout,
  Microscope,
  ShieldAlert,
  FileText,
  Settings,
  Bot,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { useTranslation } from "react-i18next";

const ITEMS = [
  { to: "/", key: "command", icon: LayoutDashboard, end: true },
  { to: "/map", key: "map", icon: MapIcon },
  { to: "/alerts", key: "alerts", icon: ShieldAlert },
  { to: "/simulator", key: "simulator", icon: FlaskConical },
  { to: "/biodiversity", key: "biodiversity", icon: Sprout },
  { to: "/lab", key: "lab", icon: Microscope },
  { to: "/assistant", key: "assistant", icon: Bot },
  { to: "/reports", key: "reports", icon: FileText },
  { to: "/admin", key: "admin", icon: Settings },
  { to: "/demo", key: "demo", icon: Presentation },
] as const;

export default function Sidebar({ open, onClose }: { open?: boolean; onClose?: () => void }) {
  const { t } = useTranslation();

  return (
    <>
      {open && (
        <div className="fixed inset-0 z-30 bg-black/50 lg:hidden" onClick={onClose} />
      )}
      <nav
        className={`fixed inset-y-0 z-40 flex w-16 flex-col items-center gap-1 border-e border-border bg-surface py-3
          transition-transform lg:translate-x-0
          ${open ? "translate-x-0" : "-translate-x-full rtl:translate-x-full rtl:lg:translate-x-0"}`}
        style={{ width: "var(--sidebar-width)" }}
        aria-label="main"
      >
        <div className="mb-3 flex w-full justify-end px-1 lg:hidden">
          <button onClick={onClose} className="p-1 text-text-muted" aria-label="close">
            <X size={18} />
          </button>
        </div>
        {ITEMS.map(({ to, key, icon: Icon, ...rest }) => (
          <NavLink
            key={to}
            to={to}
            end={"end" in rest ? rest.end : false}
            title={t(`nav.${key}`)}
            className={({ isActive }) =>
              `flex h-11 w-11 items-center justify-center rounded-md transition-colors ${
                isActive
                  ? "bg-accent/15 text-accent"
                  : "text-text-muted hover:bg-surface-raised hover:text-text"
              }`
            }
          >
            <Icon size={20} strokeWidth={1.8} />
          </NavLink>
        ))}
      </nav>
    </>
  );
}
