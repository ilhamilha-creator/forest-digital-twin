import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";

interface Msg {
  role: "user" | "assistant";
  text: string;
  mode?: string;
}

/** Phase 7 — assistant RAG (Ollama si dispo, sinon mode dégradé honnête). */
export default function AssistantPage() {
  const { t } = useTranslation();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  const ask = async () => {
    const q = input.trim();
    if (!q || busy) return;
    setInput("");
    setMsgs((m) => [...m, { role: "user", text: q }]);
    setBusy(true);
    try {
      const r = await api.post<{ answer: string; mode: string }>("/assistant/ask", {
        question: q,
      });
      setMsgs((m) => [...m, { role: "assistant", text: r.answer, mode: r.mode }]);
    } catch {
      setMsgs((m) => [
        ...m,
        { role: "assistant", text: "Erreur lors de la requête.", mode: "error" },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex h-full flex-col p-6">
      <h1 className="mb-1 text-xl font-semibold">{t("nav.assistant")}</h1>
      <p className="mb-4 text-sm text-text-muted">
        Contexte : documents projet + KPIs réels. Si Ollama est absent, mode dégradé
        (réponses factuelles, sans LLM) — étiqueté honnêtement.
      </p>

      <div className="flex-1 space-y-3 overflow-y-auto rounded-lg border border-border bg-surface/50 p-4">
        {msgs.length === 0 && (
          <p className="text-sm text-text-muted">
            Essayez : « Quel est le risque incendie ? », « Parlez-moi du NDVI »,
            « Les capteurs sont-ils réels ? »
          </p>
        )}
        {msgs.map((m, i) => (
          <div
            key={i}
            className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${
              m.role === "user"
                ? "ms-auto bg-accent/20 text-text"
                : "bg-surface-raised text-text"
            }`}
          >
            <p className="whitespace-pre-wrap">{m.text}</p>
            {m.mode === "degraded" && (
              <span className="mt-1 inline-block rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
                mode dégradé — pas de LLM
              </span>
            )}
            {m.mode === "ollama" && (
              <span className="mt-1 inline-block rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] text-emerald-300">
                Ollama
              </span>
            )}
          </div>
        ))}
        {busy && <p className="text-xs text-text-muted">réflexion…</p>}
      </div>

      <div className="mt-3 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && ask()}
          placeholder="Posez une question…"
          className="flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm"
        />
        <button
          onClick={ask}
          disabled={busy || !input.trim()}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg disabled:opacity-50"
        >
          Envoyer
        </button>
      </div>
    </div>
  );
}
