import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import {
  useCommandCenter,
  useLatestMetrics,
  useZonesGeoJSON,
} from "../lib/queries";
import { PARCEL_CENTER } from "../lib/parcel";

/**
 * Phase 5 — jumeau 3D simplifié + simulateur What-If.
 * - Zones extrudées : hauteur ∝ NDVI, couleur ∝ risque (données réelles).
 * - What-If : sliders météo → score de risque heuristique CLIENT-SIDE,
 *   clairement étiqueté "simulation" (pas un modèle entraîné).
 */

const METERS_PER_DEG_LAT = 111_320;

function project(lon: number, lat: number): [number, number] {
  const dx = (lon - PARCEL_CENTER[0]) * METERS_PER_DEG_LAT * Math.cos((PARCEL_CENTER[1] * Math.PI) / 180);
  const dy = (lat - PARCEL_CENTER[1]) * METERS_PER_DEG_LAT;
  return [dx, -dy]; // y inversé pour orienter nord vers le haut
}

function ringToShape(coords: number[][]): THREE.Shape | null {
  if (coords.length < 4) return null;
  const shape = new THREE.Shape();
  coords.forEach(([lon, lat], i) => {
    const [x, y] = project(lon, lat);
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  });
  shape.closePath();
  return shape;
}

function riskColor(score: number): THREE.Color {
  // 0 (sûr) → vert, 1 (critique) → rouge
  return new THREE.Color().setHSL(0.33 * (1 - score), 0.75, 0.45);
}

/** Heuristique What-If documentée — PAS un modèle ML. */
function whatIfRisk(base: number, tempDelta: number, precipDelta: number, windDelta: number): number {
  // +temp et -pluie et +vent augmentent le risque de feu ; borné [0,1]
  const r = base + tempDelta * 0.015 + (-precipDelta) * 0.01 + windDelta * 0.008;
  return Math.max(0, Math.min(1, r));
}

export default function TwinPage() {
  const { t } = useTranslation();
  const mountRef = useRef<HTMLDivElement>(null);
  const zonesQuery = useZonesGeoJSON();
  const metricsQuery = useLatestMetrics();
  const commandQuery = useCommandCenter();

  const [tempDelta, setTempDelta] = useState(0);
  const [precipDelta, setPrecipDelta] = useState(0);
  const [windDelta, setWindDelta] = useState(0);

  const ndviByZone = useMemo(() => {
    const m = new Map<string, number>();
    for (const r of metricsQuery.data ?? []) {
      if (r.metric === "ndvi") m.set(r.zone_id, r.value);
    }
    return m;
  }, [metricsQuery.data]);

  const riskByZone = useMemo(() => {
    const m = new Map<string, number>();
    for (const z of commandQuery.data?.zones_by_priority ?? []) {
      m.set(z.zone_id, (z.risk_fire ?? 0) + (z.risk_drought ?? 0));
    }
    return m;
  }, [commandQuery.data]);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount || !zonesQuery.data) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b1210);
    const camera = new THREE.PerspectiveCamera(55, mount.clientWidth / mount.clientHeight, 0.1, 5000);
    camera.position.set(0, -900, 700);

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(mount.clientWidth, mount.clientHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mount.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 0, 0);
    controls.enableDamping = true;

    scene.add(new THREE.AmbientLight(0xffffff, 0.7));
    const dir = new THREE.DirectionalLight(0xffffff, 0.9);
    dir.position.set(300, -500, 400);
    scene.add(dir);

    const group = new THREE.Group();
    scene.add(group);

    // sol
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(4000, 4000),
      new THREE.MeshStandardMaterial({ color: 0x101a15, roughness: 1 }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -2;
    scene.add(ground);
    const grid = new THREE.GridHelper(4000, 40, 0x2c6b4f, 0x1c2b24);
    grid.rotation.x = Math.PI / 2;
    grid.position.y = -1;
    scene.add(grid);

    // mailles zones
    const meshes: { mesh: THREE.Mesh; zoneId: string }[] = [];
    for (const f of zonesQuery.data.features) {
      if (f.properties.code === "PARCELLE") continue;
      const geom = f.geometry as GeoJSON.Polygon;
      const ring = geom.coordinates[0] as number[][];
      const shape = ringToShape(ring);
      if (!shape) continue;
      const ndvi = ndviByZone.get(f.properties.id) ?? 0.3;
      const h = 8 + ndvi * 60; // hauteur ∝ NDVI
      const geo = new THREE.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false });
      geo.rotateX(Math.PI / 2); // shape XY → plan XZ, extrusion vers +Y
      const mesh = new THREE.Mesh(
        geo,
        new THREE.MeshStandardMaterial({
          color: riskColor(riskByZone.get(f.properties.id) ?? 0.2),
          roughness: 0.8,
          transparent: true,
          opacity: 0.92,
        }),
      );
      group.add(mesh);
      meshes.push({ mesh, zoneId: f.properties.id });
    }

    // contour parcelle
    const parcel = zonesQuery.data.parcel.geometry as GeoJSON.Polygon;
    const pshape = ringToShape(parcel.coordinates[0] as number[][]);
    if (pshape) {
      const pgeo = new THREE.ExtrudeGeometry(pshape, { depth: 2, bevelEnabled: false });
      pgeo.rotateX(Math.PI / 2);
      const pm = new THREE.Mesh(
        pgeo,
        new THREE.MeshBasicMaterial({ color: 0x6fb3a2, wireframe: true, transparent: true, opacity: 0.6 }),
      );
      scene.add(pm);
    }

    // What-If : recalcul des couleurs via attribut data
    const applyWhatIf = () => {
      for (const { mesh, zoneId } of meshes) {
        const base = Math.min(1, (riskByZone.get(zoneId) ?? 0.2) / 2);
        const r = whatIfRisk(base, tempDelta, precipDelta, windDelta);
        (mesh.material as THREE.MeshStandardMaterial).color.copy(riskColor(r));
        (mesh.material as THREE.MeshStandardMaterial).emissive?.setHex(r > 0.66 ? 0x661111 : 0x000000);
      }
    };
    applyWhatIf();

    const onResize = () => {
      camera.aspect = mount.clientWidth / mount.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(mount.clientWidth, mount.clientHeight);
    };
    window.addEventListener("resize", onResize);

    let raf = 0;
    const loop = () => {
      raf = requestAnimationFrame(loop);
      controls.update();
      renderer.render(scene, camera);
    };
    loop();

    // expose apply via dataset hack: store on element
    (mount as HTMLElement & { __applyWhatIf?: () => void }).__applyWhatIf = applyWhatIf;

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      controls.dispose();
      renderer.dispose();
      mount.removeChild(renderer.domElement);
      scene.traverse((o) => {
        if (o instanceof THREE.Mesh) {
          o.geometry.dispose();
          (o.material as THREE.Material).dispose();
        }
      });
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zonesQuery.data, ndviByZone, riskByZone]);

  // What-If sliders → repaint
  useEffect(() => {
    const mount = mountRef.current as (HTMLElement & { __applyWhatIf?: () => void }) | null;
    mount?.__applyWhatIf?.();
  }, [tempDelta, precipDelta, windDelta]);

  const loading = zonesQuery.isLoading;

  return (
    <div className="flex h-full w-full">
      <div ref={mountRef} className="relative flex-1" />
      <aside className="w-72 shrink-0 space-y-4 overflow-y-auto border-s border-border bg-surface/80 p-4">
        <div>
          <h2 className="text-sm font-semibold">{t("nav.simulator")}</h2>
          <p className="mt-1 text-[11px] leading-snug text-text-muted">
            Hauteur des mailles ∝ NDVI (Sentinel-2). Couleur ∝ risque.
          </p>
        </div>

        <div className="space-y-3 rounded-lg border border-border p-3">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            What-If — simulation
          </h3>
          {(
            [
              ["Température", tempDelta, setTempDelta, -5, 10, "°C"],
              ["Précipitations", precipDelta, setPrecipDelta, -100, 100, "%"],
              ["Vent", windDelta, setWindDelta, -20, 40, "km/h"],
            ] as const
          ).map(([label, val, set, min, max, unit]) => (
            <label key={label} className="block text-xs">
              <span className="flex justify-between">
                {label}
                <b>
                  {val > 0 ? "+" : ""}
                  {val}
                  {unit}
                </b>
              </span>
              <input
                type="range"
                min={min}
                max={max}
                value={val}
                onChange={(e) => set(Number(e.target.value))}
                className="mt-1 w-full accent-accent"
              />
            </label>
          ))}
          <p className="rounded bg-amber-500/10 p-2 text-[10px] leading-snug text-amber-300">
            Heuristique simplifiée côté client — ce n'est PAS une sortie du modèle ML.
            Base : risques calculés par le moteur de scoring.
          </p>
        </div>

        <div className="rounded-lg border border-border p-3 text-xs">
          <div className="mb-1 font-semibold">Légende</div>
          <div className="flex items-center gap-2">
            <span className="inline-block h-3 w-3 rounded-sm bg-green-600" /> Risque faible
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-block h-3 w-3 rounded-sm bg-red-600" /> Risque élevé
          </div>
          <div className="mt-2 text-[10px] text-text-muted">
            {loading ? "Chargement…" : `${zonesQuery.data?.features.length ?? 0} mailles`}
          </div>
        </div>
      </aside>
    </div>
  );
}
