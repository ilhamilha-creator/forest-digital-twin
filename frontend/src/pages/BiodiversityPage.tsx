import { useTranslation } from "react-i18next";

import { useBiodiversitySummary } from "../lib/queries";

/** Phase 6 — biodiversité GBIF (données réelles). */
export default function BiodiversityPage() {
  const { t } = useTranslation();
  const q = useBiodiversitySummary();
  const d = q.data;

  return (
    <div className="h-full overflow-y-auto p-6">
      <h1 className="mb-1 text-xl font-semibold">{t("nav.biodiversity")}</h1>
      <p className="mb-6 text-sm text-text-muted">
        Occurrences GBIF dans l'emprise de la parcelle — données réelles, source : GBIF.org.
      </p>

      {q.isLoading && <p className="text-sm text-text-muted">Chargement…</p>}
      {q.isError && <p className="text-sm text-red-400">Erreur de chargement.</p>}

      {d && (
        <>
          <div className="mb-6 grid grid-cols-2 gap-4 md:grid-cols-4">
            <div className="rounded-lg border border-border bg-surface p-4">
              <div className="text-2xl font-bold text-accent">{d.total_observations}</div>
              <div className="text-xs text-text-muted">observations</div>
            </div>
            <div className="rounded-lg border border-border bg-surface p-4">
              <div className="text-2xl font-bold text-accent">{d.distinct_species}</div>
              <div className="text-xs text-text-muted">espèces distinctes</div>
            </div>
            <div className="rounded-lg border border-border bg-surface p-4">
              <div className="text-2xl font-bold">{d.by_kingdom.length}</div>
              <div className="text-xs text-text-muted">règnes représentés</div>
            </div>
            <div className="rounded-lg border border-border bg-surface p-4">
              <div className="text-sm font-semibold">{d.source}</div>
              <div className="text-xs text-text-muted">source des données</div>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <section className="rounded-lg border border-border bg-surface p-4">
              <h2 className="mb-3 text-sm font-semibold">Espèces les plus observées</h2>
              <table className="w-full text-sm">
                <tbody>
                  {d.top_species.map((s) => (
                    <tr key={s.scientific_name} className="border-b border-border/50 last:border-0">
                      <td className="py-1.5 italic">{s.scientific_name}</td>
                      <td className="py-1.5 text-end text-text-muted">{s.count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            <section className="rounded-lg border border-border bg-surface p-4">
              <h2 className="mb-3 text-sm font-semibold">Par règne</h2>
              <ul className="space-y-2">
                {d.by_kingdom.map((k) => (
                  <li key={k.kingdom ?? "?"} className="flex items-center justify-between text-sm">
                    <span>{k.kingdom ?? "inconnu"}</span>
                    <span className="text-text-muted">{k.count}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-4 text-[11px] leading-snug text-text-muted">
                Visualisez les occurrences sur la carte (couche « Biodiversité »).
              </p>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
