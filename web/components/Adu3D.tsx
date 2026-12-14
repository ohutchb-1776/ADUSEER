"use client";

import { Canvas } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import { useMemo, useRef, useSyncExternalStore } from "react";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import { bboxOf, type Poly, type Ring } from "@/lib/geometry";
import { ASSUMED_BUILDING_HEIGHT_FT, type PlanData } from "@/lib/plan";

const COLORS = { ground: "#DDE3E6", lot: "#F6F8F8", building: "#C9D1D5", buoy: "#EDB22A", edge: "#2B3135" };

function subscribeReducedMotion(cb: () => void) {
  const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
  mq.addEventListener("change", cb);
  return () => mq.removeEventListener("change", cb);
}
const useReducedMotion = () =>
  useSyncExternalStore(
    subscribeReducedMotion,
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    () => true,
  );

function toShape(poly: Poly): THREE.Shape {
  const [outer, ...holes] = poly;
  const shape = new THREE.Shape(outer.map(([x, y]) => new THREE.Vector2(x, y)));
  shape.holes = holes.map((h) => new THREE.Path(h.map(([x, y]) => new THREE.Vector2(x, y))));
  return shape;
}

/** A polygon extruded straight up from `base` to `base + height` (feet). */
function Prism({ polys, height, base = 0, color, opacity = 1 }: { polys: Poly[]; height: number; base?: number; color: string; opacity?: number }) {
  const geometry = useMemo(
    () => new THREE.ExtrudeGeometry(polys.map(toShape), { depth: height, bevelEnabled: false }),
    [polys, height],
  );
  const edges = useMemo(() => new THREE.EdgesGeometry(geometry), [geometry]);
  return (
    // Shape space is x = east, y = north; rotate so extrusion points up and north is -z.
    <group rotation={[-Math.PI / 2, 0, 0]} position={[0, base, 0]}>
      <mesh geometry={geometry} castShadow receiveShadow>
        <meshStandardMaterial color={color} transparent={opacity < 1} opacity={opacity} roughness={0.9} />
      </mesh>
      <lineSegments geometry={edges}>
        <lineBasicMaterial color={COLORS.edge} />
      </lineSegments>
    </group>
  );
}

export default function Adu3D({ plan, label }: { plan: PlanData; label: string }) {
  const reduceMotion = useReducedMotion();
  const controls = useRef<OrbitControlsImpl>(null);

  const span = useMemo(() => {
    const [a, b, c, d] = bboxOf(plan.lotLocal.flatMap((p) => p[0]));
    return Math.max(c - a, d - b, 40);
  }, [plan.lotLocal]);
  const aduPolys = useMemo<Poly[] | null>(
    () => (plan.aduLocal ? [[[...plan.aduLocal, plan.aduLocal[0]] as Ring]] : null),
    [plan.aduLocal],
  );

  const rotate = (delta: number) => {
    const c = controls.current;
    if (!c) return;
    c.setAzimuthalAngle(c.getAzimuthalAngle() + delta);
    c.update();
  };

  return (
    <div className="plan-canvas">
      <div role="img" aria-label={label} style={{ position: "absolute", inset: 0 }}>
        <Canvas
          frameloop="demand"
          shadows
          dpr={[1, 2]}
          camera={{ position: [span * 0.75, span * 0.85, span * 1.05], fov: 40, near: 1, far: span * 20 }}
          gl={{ preserveDrawingBuffer: true }}
        >
          <color attach="background" args={[COLORS.ground]} />
          <hemisphereLight args={["#ffffff", "#8a9499", 1.4]} />
          <directionalLight position={[span, span * 1.6, span * 0.6]} intensity={1.6} castShadow />
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.05, 0]} receiveShadow>
            <planeGeometry args={[span * 6, span * 6]} />
            <meshStandardMaterial color={COLORS.ground} />
          </mesh>
          <Prism polys={plan.lotLocal} height={0.6} color={COLORS.lot} />
          {plan.buildableLocal && (
            <Prism polys={plan.buildableLocal} height={0.1} base={0.6} color={COLORS.buoy} opacity={0.35} />
          )}
          {plan.buildingsLocal.map((b, i) => (
            <Prism key={i} polys={b} height={ASSUMED_BUILDING_HEIGHT_FT} base={0.6} color={COLORS.building} />
          ))}
          {aduPolys && plan.aduHeightFt && (
            <Prism polys={aduPolys} height={plan.aduHeightFt} base={0.7} color={COLORS.buoy} />
          )}
          <OrbitControls
            ref={controls}
            makeDefault
            enableDamping={!reduceMotion}
            maxPolarAngle={Math.PI / 2.15}
            minDistance={span * 0.5}
            maxDistance={span * 4}
          />
        </Canvas>
      </div>
      <div className="controls-3d" role="group" aria-label="3D view controls">
        <button type="button" onClick={() => rotate(-Math.PI / 8)} aria-label="Turn view left">
          ⟲
        </button>
        <button type="button" onClick={() => rotate(Math.PI / 8)} aria-label="Turn view right">
          ⟳
        </button>
        <button type="button" onClick={() => controls.current?.reset()}>
          Reset
        </button>
      </div>
    </div>
  );
}
