/**
 * Parcelle Nord-Rif A1 — emprise approximative.
 *
 * ATTENTION : polygone provisionnel en attendant le SIG officiel de la parcelle.
 * Centré sur le massif du Tazekka / contreforts du Rif occidental
 * (~35.22°N, 5.30°W, province de Chefchaouen). À remplacer par le
 * polygone cadastral dès qu'il est fourni — voir docs/AUDIT.md.
 */
export const PARCEL_CENTER: [number, number] = [-5.3, 35.22];
export const PARCEL_BBOX: [number, number, number, number] = [
  -5.36, 35.18, -5.24, 35.26,
];

export const PARCEL_GEOJSON = {
  type: "FeatureCollection" as const,
  features: [
    {
      type: "Feature" as const,
      properties: { name: "Parcelle Nord-Rif A1", approx: true },
      geometry: {
        type: "Polygon" as const,
        coordinates: [
          [
            [-5.345, 35.195],
            [-5.295, 35.19],
            [-5.26, 35.205],
            [-5.255, 35.235],
            [-5.28, 35.255],
            [-5.315, 35.26],
            [-5.345, 35.24],
            [-5.352, 35.215],
            [-5.345, 35.195],
          ],
        ],
      },
    },
  ],
};
