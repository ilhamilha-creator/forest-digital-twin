import { Pause, Play, SkipBack } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useTimeline } from "../lib/queries";

/**
 * Signature element — temporal timeline.
 * Observed dates come from /api/v1/timeline (real ingestion dates).
 * Forecast segment J+7 is hatched; populated by ML service in Phase 4.
 */
export default function Timeline() {
  const { t } = useTranslation();
  const { data } = useTimeline();
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(0.5);

  const dates = data?.observed_dates ?? [];
  const firstYear = dates[0]?.slice(0, 4) ?? "2020";
  const lastYear = (dates[dates.length - 1] ?? "2026").slice(0, 4);
  const hasData = dates.length > 0;

  return (
    <div
      className="flex items-center gap-3 border-t border-border bg-surface px-4"
      style={{ height: "var(--timeline-height)" }}
      role="slider"
      aria-label={t("timeline.observed")}
      aria-valuemin={Number(firstYear)}
      aria-valuemax={Number(lastYear)}
    >
      <button
        className="rounded-md p-2 text-text-muted hover:bg-surface-raised disabled:opacity-40"
        onClick={() => setPlaying((p) => !p)}
        disabled={!hasData}
        aria-label={t("timeline.play")}
      >
        {playing ? <Pause size={18} /> : <Play size={18} />}
      </button>
      <button
        className="rounded-md p-2 text-text-muted hover:bg-surface-raised"
        title={t("timeline.replay2022")}
        aria-label={t("timeline.replay2022")}
        disabled={!hasData}
      >
        <SkipBack size={18} />
      </button>

      <div className="relative h-10 flex-1">
        {/* observed zone */}
        <div className="absolute inset-x-0 top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-surface-raised" />
        {/* tick marks at each observed date */}
        {hasData &&
          dates.map((d, i) => (
            <div
              key={d}
              className="absolute top-1/2 h-2.5 w-px -translate-y-1/2 bg-text-muted/50"
              style={{ insetInlineStart: `${(i / Math.max(dates.length - 1, 1)) * 88}%` }}
              title={d}
            />
          ))}
        {/* predicted zone (J+7) — hatched */}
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
          disabled={!hasData}
          className="absolute inset-0 h-full w-full cursor-pointer opacity-0 disabled:cursor-not-allowed"
          aria-label="timeline cursor"
        />
        <div
          className="pointer-events-none absolute top-1/2 h-4 w-0.5 -translate-y-1/2 bg-accent"
          style={{ insetInlineStart: `${position * 88}%` }}
        />
        <div className="pointer-events-none absolute inset-x-0 top-full flex justify-between text-[10px] text-text-muted">
          <span>{firstYear}</span>
          <span>{lastYear}</span>
          <span className="text-accent">J+7</span>
        </div>
      </div>

      <span className="hidden text-xs text-text-muted sm:inline">
        {hasData
          ? `${dates.length} ${t("timeline.observed").toLowerCase()} · ${t("timeline.predicted")}`
          : t("dashboard.noData")}
      </span>
    </div>
  );
}
