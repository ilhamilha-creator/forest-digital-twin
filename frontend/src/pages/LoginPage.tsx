import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { login } from "../lib/api";
import { useAuthStore } from "../lib/authStore";

export default function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const setUser = useAuthStore((s) => s.setUser);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => login(email, password),
    onSuccess: (user) => {
      setUser(user);
      navigate("/", { replace: true });
    },
    onError: () => setError(t("errors.generic")),
  });

  return (
    <div className="flex min-h-full items-center justify-center bg-bg p-4">
      <form
        className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-lg"
        onSubmit={(e) => {
          e.preventDefault();
          mutation.mutate();
        }}
      >
        <h1 className="mb-1 text-xl font-semibold">{t("app.name")}</h1>
        <p className="mb-6 text-sm text-text-muted">{t("app.subtitle")}</p>

        <label className="mb-1 block text-sm">{t("auth.email")}</label>
        <input
          type="email"
          required
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="mb-4 w-full rounded-md border border-border bg-bg px-3 py-2 text-text outline-none focus:border-accent"
        />

        <label className="mb-1 block text-sm">{t("auth.password")}</label>
        <input
          type="password"
          required
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="mb-4 w-full rounded-md border border-border bg-bg px-3 py-2 text-text outline-none focus:border-accent"
        />

        {error && <p className="mb-3 text-sm text-risk-critical">{error}</p>}

        <button
          type="submit"
          disabled={mutation.isPending}
          className="w-full rounded-md bg-accent px-4 py-2 font-medium text-bg transition-colors hover:bg-accent-strong disabled:opacity-50"
        >
          {mutation.isPending ? "…" : t("auth.submit")}
        </button>

        <p className="mt-4 text-xs text-text-muted">{t("auth.demoHint")}</p>
      </form>
    </div>
  );
}
