import { useQuery } from "@tanstack/react-query";

import { api } from "./api";

export interface ZoneFeature {
  type: "Feature";
  geometry: GeoJSON.Geometry;
  properties: {
    id: string;
    code: string;
    name: string;
    area_ha: number | null;
    health_score: number | null;
    risk_level: string | null;
  };
}

export interface ZonesGeoJSON {
  type: "FeatureCollection";
  features: ZoneFeature[];
  parcel: GeoJSON.Feature;
}

export interface MetricPoint {
  date: string;
  value: number;
  zone_id: string;
  source: string;
  nature: "observed" | "interpolated" | "predicted" | "simulated";
  observed_at?: string | null;
  quality?: Record<string, unknown> | null;
}

export interface LatestMetric {
  zone_id: string;
  metric: string;
  date: string;
  value: number;
  source: string;
  nature: string;
}

export interface TimelineData {
  observed_dates: string[];
  forecast_horizon_days: number;
  note: string;
}

export function useZonesGeoJSON() {
  return useQuery({
    queryKey: ["zones-geojson"],
    queryFn: () => api.get<ZonesGeoJSON>("/zones/geojson"),
    staleTime: 60_000,
  });
}

export function useTimeline() {
  return useQuery({
    queryKey: ["timeline"],
    queryFn: () => api.get<TimelineData>("/timeline"),
    staleTime: 60_000,
  });
}

export function useLatestMetrics() {
  return useQuery({
    queryKey: ["metrics-latest"],
    queryFn: () => api.get<LatestMetric[]>("/metrics/latest"),
    staleTime: 60_000,
  });
}

export function useMetricSeries(metric: string, zoneId?: string) {
  const params = new URLSearchParams({ metric });
  if (zoneId) params.set("zone_id", zoneId);
  return useQuery({
    queryKey: ["metric-series", metric, zoneId ?? "all"],
    queryFn: () => api.get<MetricPoint[]>(`/metrics?${params}`),
    staleTime: 60_000,
  });
}

// --- Phase 3: command center & alerts ---

export interface CommandCenter {
  as_of: string;
  situation: {
    text: string;
    zone_id: string | null;
    zone_code: string | null;
    risk_level: string | null;
    generated_by: string;
    as_of?: string;
  };
  kpis: {
    health_score: number | null;
    fire_risk_max: number | null;
    drought_risk_max: number | null;
    active_alerts: number;
  };
  zones_by_priority: {
    zone_id: string;
    code: string | null;
    name: string | null;
    risk_level: string | null;
    risk_fire: number | null;
    risk_drought: number | null;
    health_score: number | null;
  }[];
  trends_7d: Record<string, { date: string; value: number }[]>;
}

export function useCommandCenter() {
  return useQuery({
    queryKey: ["command-center"],
    queryFn: () => api.get<CommandCenter>("/command-center"),
    staleTime: 30_000,
  });
}

export interface AlertItem {
  id: string;
  zone_id: string;
  zone_code: string | null;
  type: string;
  severity: "warning" | "high" | "critical";
  status: "new" | "acknowledged" | "in_progress" | "resolved" | "false_positive";
  title: string;
  explanation: {
    values?: Record<string, number>;
    thresholds?: Record<string, number>;
    scores?: Record<string, number>;
    nature?: string;
  };
  triggered_at: string | null;
  resolved_at: string | null;
}

export function useAlerts(status?: string) {
  const params = status ? `?status=${status}` : "";
  return useQuery({
    queryKey: ["alerts", status ?? "all"],
    queryFn: () => api.get<AlertItem[]>(`/alerts${params}`),
    staleTime: 30_000,
  });
}
