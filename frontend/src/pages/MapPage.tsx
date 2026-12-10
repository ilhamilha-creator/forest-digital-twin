import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { PARCEL_BBOX, PARCEL_CENTER, PARCEL_GEOJSON } from "../lib/parcel";

const LAYER_KEYS = [
  "satellite",
  "ndvi",
  "ndmi",
  "nbr",
  "risk",
  "sensors",
  "alerts",
  "biodiversity",
] as const;
type LayerKey = (typeof LAYER_KEYS)[number];

/** Dark basemap matching the design tokens; satellite tiles added in Phase 2. */
const DARK_STYLE =
  "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";
const LIGHT_STYLE =
  "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";

export default function MapPage() {
  const { t, i18n } = useTranslation();
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [ready, setReady] = useState(false);
  const [layers, setLayers] = useState<Record<LayerKey, boolean>>({
    satellite: false,
    ndvi: false,
    ndmi: false,
    nbr: false,
    risk: false,
    sensors: false,
    alerts: false,
    biodiversity: false,
  });
  const [theme, setTheme] = useState<"dark" | "light">("dark");

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: DARK_STYLE,
      center: PARCEL_CENTER,
      zoom: 11,
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(new maplibregl.ScaleControl(), "bottom-left");

    map.on("load", () => {
      map.addSource("parcel", { type: "geojson", data: PARCEL_GEOJSON });
      map.addLayer({
        id: "parcel-fill",
        type: "fill",
        source: "parcel",
        paint: { "fill-color": "#6fb3a2", "fill-opacity": 0.08 },
      });
      map.addLayer({
        id: "parcel-line",
        type: "line",
        source: "parcel",
        paint: { "line-color": "#6fb3a2", "line-width": 2, "line-dasharray": [2, 1] },
      });
      // dashed = approximate parcel pending official geometry
      setReady(true);
    });

    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Theme switch — swap basemap style, keep camera
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    map.setStyle(theme === "dark" ? DARK_STYLE : LIGHT_STYLE);
    map.once("style.load", () => {
      map.addSource("parcel", { type: "geojson", data: PARCEL_GEOJSON });
      map.addLayer({
        id: "parcel-fill",
        type: "fill",
        source: "parcel",
        paint: { "fill-color": "#6fb3a2", "fill-opacity": 0.08 },
      });
      map.addLayer({
        id: "parcel-line",
        type: "line",
        source: "parcel",
        paint: { "line-color": "#6fb3a2", "line-width": 2, "line-dasharray": [2, 1] },
      });
    });
  }, [theme, ready]);

  const toggleLayer = (k: LayerKey) =>
    setLayers((prev) => ({ ...prev, [k]: !prev[k] }));

  return (
    <div className="relative h-full w-full" dir={i18n.dir()}>
      <div ref={containerRef} className="absolute inset-0" />

      {/* Layer panel */}
      <aside className="absolute start-3 top-3 w-52 rounded-lg border border-border bg-surface/90 p-3 backdrop-blur">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-text-muted">
          {t("map.layers")}
        </h2>
        <ul className="space-y-1">
          {LAYER_KEYS.map((k) => (
            <li key={k}>
              <label className="flex cursor-pointer items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={layers[k]}
                  onChange={() => toggleLayer(k)}
                  className="accent-accent"
                />
                {t(`map.${k}`)}
                {k === "sensors" && (
                  <span className="ms-auto text-[10px] text-text-muted">sim.</span>
                )}
              </label>
            </li>
          ))}
        </ul>
        <p className="mt-3 border-t border-border pt-2 text-[10px] leading-snug text-text-muted">
          {PARCEL_BBOX.join(", ")} — emprise approximative
        </p>
      </aside>

      {/* Toolbar */}
      <div className="absolute end-3 top-3 flex flex-col gap-1 rounded-lg border border-border bg-surface/90 p-1 backdrop-blur">
        <button
          onClick={() => setTheme((th) => (th === "dark" ? "light" : "dark"))}
          className="rounded px-2 py-1 text-xs text-text-muted hover:bg-surface-raised"
        >
          {theme === "dark" ? "☀" : "☾"}
        </button>
        <button className="rounded px-2 py-1 text-start text-xs text-text-muted hover:bg-surface-raised">
          {t("map.measure")}
        </button>
        <button className="rounded px-2 py-1 text-start text-xs text-text-muted hover:bg-surface-raised">
          {t("map.draw")}
        </button>
        <button className="rounded px-2 py-1 text-start text-xs text-text-muted hover:bg-surface-raised">
          {t("map.export")}
        </button>
      </div>
    </div>
  );
}
