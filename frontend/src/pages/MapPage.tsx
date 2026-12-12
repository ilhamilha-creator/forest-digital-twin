import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import {
  useBiodiversityOccurrences,
  useLatestMetrics,
  useLatestReadings,
  useSensors,
  useZonesGeoJSON,
} from "../lib/queries";
import { PARCEL_BBOX, PARCEL_CENTER } from "../lib/parcel";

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

const DARK_STYLE =
  "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";
const LIGHT_STYLE =
  "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";

const SATELLITE_TILES =
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";

/** NDVI → color (vegetation gradient, daltonism-friendly-ish + legend labels). */
const NDVI_STOPS: [number, string][] = [
  [0.0, "#8a5a2b"],
  [0.2, "#c9a86a"],
  [0.4, "#7ba05b"],
  [0.6, "#3f7d4e"],
  [0.8, "#2c6b4f"],
];

function ndviColorExpr(): maplibregl.ExpressionSpecification {
  const expr: unknown[] = ["interpolate", ["linear"], ["get", "ndvi_value"]];
  for (const [v, c] of NDVI_STOPS) expr.push(v, c);
  return expr as maplibregl.ExpressionSpecification;
}

export default function MapPage() {
  const { t, i18n } = useTranslation();
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [styleReady, setStyleReady] = useState(false);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [selectedDate, setSelectedDate] = useState<string | null>(null);

  const [layers, setLayers] = useState<Record<LayerKey, boolean>>({
    satellite: true,
    ndvi: true,
    ndmi: false,
    nbr: false,
    risk: false,
    sensors: false,
    alerts: false,
    biodiversity: false,
  });

  const zonesQuery = useZonesGeoJSON();
  const metricsQuery = useLatestMetrics();
  const sensorsQuery = useSensors();
  const readingsQuery = useLatestReadings();
  const bioQuery = useBiodiversityOccurrences(800);

  // Merge zone geometry + latest NDVI value into one GeoJSON for choropleth
  const zonesNdvi = useMemo(() => {
    if (!zonesQuery.data) return null;
    const ndviByZone = new Map<string, { v: number; date: string; nature: string }>();
    for (const m of metricsQuery.data ?? []) {
      if (m.metric === "ndvi") ndviByZone.set(m.zone_id, { v: m.value, date: m.date, nature: m.nature });
    }
    return {
      type: "FeatureCollection" as const,
      features: zonesQuery.data.features
        .filter((f) => f.properties.code !== "PARCELLE")
        .map((f) => {
          const m = ndviByZone.get(f.properties.id);
          return {
            ...f,
            properties: {
              ...f.properties,
              ndvi_value: m?.v ?? null,
              ndvi_date: m?.date ?? null,
              ndvi_nature: m?.nature ?? null,
            },
          };
        }),
    };
  }, [zonesQuery.data, metricsQuery.data]);

  // Simulated sensors + latest reading merged for popup
  const sensorsGeoJSON = useMemo(() => {
    const readingByCode = new Map(
      (readingsQuery.data ?? []).map((r) => [r.sensor_code, r]),
    );
    return {
      type: "FeatureCollection" as const,
      features: (sensorsQuery.data ?? [])
        .filter((s) => s.lat != null && s.lon != null)
        .map((s) => {
          const r = readingByCode.get(s.code);
          return {
            type: "Feature" as const,
            geometry: { type: "Point" as const, coordinates: [s.lon, s.lat] },
            properties: {
              code: s.code,
              type: s.type,
              simulated: s.simulated,
              value: r?.value ?? null,
              unit: r?.unit ?? null,
              ts: r?.ts ?? null,
            },
          };
        }),
    };
  }, [sensorsQuery.data, readingsQuery.data]);

  // GBIF occurrences (real data)
  const bioGeoJSON = useMemo(() => {
    return {
      type: "FeatureCollection" as const,
      features: (bioQuery.data ?? [])
        .filter((o) => o.lat != null && o.lon != null)
        .map((o) => ({
          type: "Feature" as const,
          geometry: {
            type: "Point" as const,
            coordinates: [o.lon as number, o.lat as number],
          },
          properties: {
            name: o.scientific_name,
            common: o.common_name,
            kingdom: o.kingdom,
            date: o.event_date,
            basis: o.basis_of_record,
          },
        })),
    };
  }, [bioQuery.data]);

  // Basemap init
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
    map.on("load", () => setStyleReady(true));
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Basemap swap on theme change — re-add data layers after style reload
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady) return;
    setStyleReady(false);
    map.setStyle(theme === "dark" ? DARK_STYLE : LIGHT_STYLE);
    map.once("style.load", () => {
      addDataLayers(map);
      setStyleReady(true);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [theme]);

  const addDataLayers = (map: maplibregl.Map) => {
    // Satellite imagery (Esri World Imagery, free for demo)
    map.addSource("satellite", {
      type: "raster",
      tiles: [SATELLITE_TILES],
      tileSize: 256,
      attribution: "Esri World Imagery",
      maxzoom: 18,
    });
    map.addLayer({
      id: "satellite-layer",
      type: "raster",
      source: "satellite",
      layout: { visibility: layers.satellite ? "visible" : "none" },
    });

    // Parcel outline (approximate — dashed)
    if (zonesQuery.data?.parcel) {
      map.addSource("parcel", { type: "geojson", data: zonesQuery.data.parcel });
      map.addLayer({
        id: "parcel-line",
        type: "line",
        source: "parcel",
        paint: { "line-color": "#6fb3a2", "line-width": 2, "line-dasharray": [2, 1] },
      });
    }

    // Zone meshes
    if (zonesNdvi) {
      map.addSource("zones", { type: "geojson", data: zonesNdvi });
      map.addLayer({
        id: "zones-fill",
        type: "fill",
        source: "zones",
        paint: {
          "fill-color": layers.ndvi ? ndviColorExpr() : "#6fb3a2",
          "fill-opacity": layers.ndvi ? 0.55 : 0.08,
        },
      });
      map.addLayer({
        id: "zones-line",
        type: "line",
        source: "zones",
        paint: { "line-color": "#0c1512", "line-width": 0.6 },
      });

      // Click → zone KPI popup
      map.on("click", "zones-fill", (e) => {
        const feat = e.features?.[0];
        if (!feat) return;
        const p = feat.properties as Record<string, unknown>;
        new maplibregl.Popup({ closeButton: true, maxWidth: "280px" })
          .setLngLat(e.lngLat)
          .setHTML(
            `<div style="font-family:sans-serif;font-size:12px">
              <b>${p.code} — ${p.name}</b><br/>
              Surface : ${p.area_ha ? Number(p.area_ha).toFixed(1) : "—"} ha<br/>
              NDVI (${p.ndvi_date ?? "—"}) : <b>${
                p.ndvi_value != null ? Number(p.ndvi_value).toFixed(3) : "—"
              }</b><br/>
              <span style="opacity:.7">source: Sentinel-2 L2A · ${p.ndvi_nature ?? ""}</span>
            </div>`,
          )
          .addTo(map);
      });
      map.on("mouseenter", "zones-fill", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "zones-fill", () => {
        map.getCanvas().style.cursor = "";
      });
    }

    // Simulated IoT sensors (amber diamonds)
    map.addSource("sensors", { type: "geojson", data: sensorsGeoJSON });
    map.addLayer({
      id: "sensors-layer",
      type: "circle",
      source: "sensors",
      layout: { visibility: layers.sensors ? "visible" : "none" },
      paint: {
        "circle-radius": 7,
        "circle-color": "#f59e0b",
        "circle-stroke-color": "#0c1512",
        "circle-stroke-width": 1.5,
      },
    });
    map.on("click", "sensors-layer", (e) => {
      const p = e.features?.[0]?.properties as Record<string, unknown> | undefined;
      if (!p) return;
      new maplibregl.Popup({ closeButton: true, maxWidth: "240px" })
        .setLngLat(e.lngLat)
        .setHTML(
          `<div style="font-family:sans-serif;font-size:12px">
            <b>${p.code}</b> — ${p.type}<br/>
            ${p.value != null ? `<b>${p.value} ${p.unit ?? ""}</b><br/>` : ""}
            <span style="opacity:.7">Données SIMULÉES · ${p.ts ?? ""}</span>
          </div>`,
        )
        .addTo(map);
    });

    // GBIF biodiversity occurrences (teal dots)
    map.addSource("biodiversity", { type: "geojson", data: bioGeoJSON });
    map.addLayer({
      id: "biodiversity-layer",
      type: "circle",
      source: "biodiversity",
      layout: { visibility: layers.biodiversity ? "visible" : "none" },
      paint: {
        "circle-radius": 3,
        "circle-color": "#2dd4bf",
        "circle-opacity": 0.55,
        "circle-stroke-width": 0,
      },
    });
    map.on("click", "biodiversity-layer", (e) => {
      const p = e.features?.[0]?.properties as Record<string, unknown> | undefined;
      if (!p) return;
      new maplibregl.Popup({ closeButton: true, maxWidth: "260px" })
        .setLngLat(e.lngLat)
        .setHTML(
          `<div style="font-family:sans-serif;font-size:12px">
            <i>${p.name}</i>${p.common ? `<br/><span>${p.common}</span>` : ""}<br/>
            <span style="opacity:.7">${p.kingdom ?? ""} · ${p.date ?? ""} · GBIF · ${p.basis ?? ""}</span>
          </div>`,
        )
        .addTo(map);
    });
  };

  // Add/update data layers when data or toggles change
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady) return;

    if (map.getLayer("satellite-layer")) {
      map.setLayoutProperty(
        "satellite-layer",
        "visibility",
        layers.satellite ? "visible" : "none",
      );
    }
    if (map.getLayer("zones-fill") && zonesNdvi) {
      map.setPaintProperty(
        "zones-fill",
        "fill-color",
        layers.ndvi ? ndviColorExpr() : "#6fb3a2",
      );
      map.setPaintProperty(
        "zones-fill",
        "fill-opacity",
        layers.ndvi ? 0.55 : 0.08,
      );
    }
    for (const id of ["sensors-layer", "biodiversity-layer"] as const) {
      const key = id === "sensors-layer" ? "sensors" : "biodiversity";
      if (map.getLayer(id)) {
        map.setLayoutProperty(
          id,
          "visibility",
          layers[key] ? "visible" : "none",
        );
      }
    }
    const sensorsSrc = map.getSource("sensors") as maplibregl.GeoJSONSource | undefined;
    sensorsSrc?.setData(sensorsGeoJSON as never);
    const bioSrc = map.getSource("biodiversity") as maplibregl.GeoJSONSource | undefined;
    bioSrc?.setData(bioGeoJSON as never);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layers, zonesNdvi, sensorsGeoJSON, bioGeoJSON, styleReady]);

  // First data arrival after style ready
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady || map.getSource("zones")) return;
    addDataLayers(map);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [styleReady, zonesNdvi]);

  const toggleLayer = (k: LayerKey) =>
    setLayers((prev) => ({ ...prev, [k]: !prev[k] }));

  const dataState = zonesQuery.isLoading
    ? "loading"
    : zonesQuery.isError
      ? "error"
      : zonesNdvi?.features.length
        ? "ready"
        : "empty";

  return (
    <div className="relative h-full w-full" dir={i18n.dir()}>
      <div ref={containerRef} className="absolute inset-0" />

      {dataState === "loading" && (
        <div className="absolute inset-0 z-10 flex items-center justify-center bg-bg/60 text-sm text-text-muted">
          Chargement des zones…
        </div>
      )}
      {dataState === "empty" && (
        <div className="absolute inset-x-4 top-16 z-10 mx-auto w-fit rounded-lg border border-border bg-surface/95 px-4 py-2 text-sm text-text-muted">
          Aucune donnée satellite ingérée — lancez le pipeline (Phase 2).
        </div>
      )}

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

        {layers.ndvi && (
          <div className="mt-3 border-t border-border pt-2">
            <div className="mb-1 text-[10px] uppercase text-text-muted">NDVI</div>
            <div
              className="h-2 w-full rounded"
              style={{
                background: `linear-gradient(to right, ${NDVI_STOPS.map(([, c]) => c).join(",")})`,
              }}
            />
            <div className="mt-0.5 flex justify-between text-[9px] text-text-muted">
              <span>0.0</span>
              <span>0.4</span>
              <span>0.8</span>
            </div>
            {metricsQuery.data?.find((m) => m.metric === "ndvi") && (
              <p className="mt-1 text-[10px] text-text-muted">
                {t("dataNature.observed")} · Sentinel-2 L2A ·{" "}
                {metricsQuery.data.find((m) => m.metric === "ndvi")?.date}
              </p>
            )}
          </div>
        )}

        <p className="mt-2 border-t border-border pt-2 text-[10px] leading-snug text-text-muted">
          emprise approximative {PARCEL_BBOX.map((v) => v.toFixed(2)).join(", ")}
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
          {t("map.compare")}
        </button>
        <select
          value={selectedDate ?? ""}
          onChange={(e) => setSelectedDate(e.target.value || null)}
          className="rounded border border-border bg-bg px-1 py-1 text-xs text-text"
          aria-label="date"
        >
          <option value="">{t("map.compare")}</option>
        </select>
      </div>
    </div>
  );
}
