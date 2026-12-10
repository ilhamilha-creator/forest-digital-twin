import { Pause, Play, SkipBack } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

/**
 * Signature element — temporal timeline.
 * Phase 1: visual scaffold only; wired to real data in Phase 2.
 * Observed range 2020→today, forecast J+7 hatched (visually distinct).
 */
export default function Timeline() {
  const { t } = useTranslation();
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(0.5); // 0..1 across observed range

  return (
    <div
      className="flex items-center gap-3 border-t border-border bg-surface px-4"
      style={{ height: "var(--timeline-height)" }}
      role="slider"
      aria-label={t("timeline.observed")}
      aria-valuemin={2020}
      aria-valuemax={2026}
    >
      <button
        className="rounded-md p-2 text-text-muted hover:bg-surface-raised"
        onClick={() => setPlaying((p) => !p)}
        aria-label={t("timeline.play")}
      >
        {playing ? <Pause size={18} /> : <Play size={18} />}
      </button>
      <button
        className="rounded-md p-2 text-text-muted hover:bg-surface-raised"
        title={t("timeline.replay2022")}
        aria-label={t("timeline.replay2022")}
      >
        <SkipBack size={18} />
      </button>

      <div className="relative h-10 flex-1">
        {/* observed zone */}
        <div className="absolute inset-x-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-surface-raised" />
        {/* predicted zone (J+7) — hatched, visually distinct */}
        <div
          className="absolute end-0 top-1/2 h-1.5 w-[12%] -translate-y-1/2 rounded-e-full"
          style={{
            background:
              "repeating-linear-gradient(45deg, var(--accent) 0 4px, transparent 4px 8px)",
            opacity: 0.6,
          }}
        />
        {/* cursor */}
        <input
          type="range"
          min={0}
          max={1000}
          value={Math.round(position * 1000)}
          onChange={(e) => setPosition(Number(e.target.value) / 1000)}
          className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
          aria-label="timeline cursor"
        />
        <div
          className="pointer-events-none absolute top-1/2 h-4 w-0.5 -translate-y-1/2 bg-accent"
          style={{ insetInlineStart: `${position * 88}%` }}
        />
        {/* ticks */}
        <div className="pointer-events-none absolute inset-x-0 top-full flex justify-between text-[10px] text-text-muted">
          {["2020", "2022", "2024", "2026"].map((y) => (
            <span key={y}>{y}</span>
          ))}
          <span className="text-accent">J+7</span>
        </div>
      </div>

      <span className="hidden text-xs text-text-muted sm:inline">
        {t("timeline.observed")} · {t("timeline.predicted")}
      </span>
    </div>
  );
}
