"use client";

import { Canvas } from "@react-three/fiber";
import { ContactShadows, Line, OrbitControls, Sky } from "@react-three/drei";
import { useMemo, useRef, useSyncExternalStore } from "react";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import { bboxOf, type Poly, type Ring, type XY } from "@/lib/geometry";
import { openings, orientedRect, ringArea, type OrientedRect } from "@/lib/massing";
import { ASSUMED_BUILDING_HEIGHT_FT, type PlanData } from "@/lib/plan";

/**
 * 3D massing of the lot. Units are feet; three.js y is up, x is east and z is south (local north = -z).
 * Existing buildings that are close to rectangular are drawn as gabled houses; other footprints as flat-roofed
 * blocks. The ADU is a gabled cottage sized to the example footprint and the zone's height limit.
 */

const C = {
  groundOut: "#D9DED6",
  lawn: "#93AE7C",
  lawnEdge: "#FFFFFF",
  buildable: "#F2B227",
  houseSiding: "#D7DCDD",
  houseRoof: "#4B5459",
  aduSiding: "#E8B23A",
  aduRoof: "#2F3A3F",
  trim: "#FAFAF7",
  glass: "#2C4653",
  door: "#14735A",
  concrete: "#B9B7B0",
};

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

/** Lap-siding texture: horizontal boards with a shadow line, repeated per wall. */
function sidingTexture(color: string, boardsHigh: number, boardsLong: number): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 64;
  const g = c.getContext("2d");
  if (!g) return null;
  g.fillStyle = color;
  g.fillRect(0, 0, 64, 64);
  for (let i = 0; i < 4; i++) {
    const y = i * 16;
    const grad = g.createLinearGradient(0, y, 0, y + 16);
    grad.addColorStop(0, "rgba(255,255,255,0.10)");
    grad.addColorStop(0.85, "rgba(0,0,0,0.04)");
    grad.addColorStop(1, "rgba(0,0,0,0.28)");
    g.fillStyle = grad;
    g.fillRect(0, y, 64, 16);
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(Math.max(1, boardsLong / 4), Math.max(1, boardsHigh / 4));
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

const toShape = (poly: Poly) => {
  const [outer, ...holes] = poly;
  const s = new THREE.Shape(outer.map(([x, y]) => new THREE.Vector2(x, y)));
  s.holes = holes.map((h) => new THREE.Path(h.map(([x, y]) => new THREE.Vector2(x, y))));
  return s;
};

/** Flat polygon(s) lying on the ground at height y. */
function Flat({ polys, y, color, opacity = 1 }: { polys: Poly[]; y: number; color: string; opacity?: number }) {
  const geo = useMemo(() => new THREE.ShapeGeometry(polys.map(toShape), 12), [polys]);
  return (
    <mesh geometry={geo} rotation={[-Math.PI / 2, 0, 0]} position={[0, y, 0]} receiveShadow>
      <meshStandardMaterial color={color} transparent={opacity < 1} opacity={opacity} roughness={1} depthWrite={opacity === 1} />
    </mesh>
  );
}

const ringTo3 = (r: Ring, y: number): [number, number, number][] => r.map(([x, n]) => [x, y, -n]);

/** One window: white frame, dark glass and a sill, set into a wall facing +z in the parent's frame. */
function Window({ x, y, z, w = 3, h = 4.2, rot = 0 }: { x: number; y: number; z: number; w?: number; h?: number; rot?: number }) {
  return (
    <group position={[x, y, z]} rotation={[0, rot, 0]}>
      <mesh castShadow>
        <boxGeometry args={[w + 0.6, h + 0.6, 0.35]} />
        <meshStandardMaterial color={C.trim} roughness={0.6} />
      </mesh>
      <mesh position={[0, 0, 0.08]}>
        <boxGeometry args={[w, h, 0.3]} />
        <meshStandardMaterial color={C.glass} roughness={0.12} metalness={0.35} />
      </mesh>
      <mesh position={[0, 0, 0.26]}>
        <boxGeometry args={[0.18, h, 0.06]} />
        <meshStandardMaterial color={C.trim} />
      </mesh>
      <mesh position={[0, 0, 0.26]}>
        <boxGeometry args={[w, 0.18, 0.06]} />
        <meshStandardMaterial color={C.trim} />
      </mesh>
      <mesh position={[0, -h / 2 - 0.35, 0.2]} castShadow>
        <boxGeometry args={[w + 1, 0.25, 0.6]} />
        <meshStandardMaterial color={C.trim} />
      </mesh>
    </group>
  );
}

interface GableProps {
  rect: OrientedRect;
  eave: number;
  ridge: number;
  siding: string;
  roof: string;
  base: number;
  door?: boolean;
  heatPump?: boolean;
}

/** A rectangular building with lap siding, corner boards, a gable roof with overhangs, windows and a door. */
function GableBuilding({ rect, eave, ridge, siding, roof, base, door = false, heatPump = false }: GableProps) {
  const L = rect.length;
  const W = rect.width;
  const o = 1.4; // roof overhang (ft)
  const rise = Math.max(ridge - eave, 2);
  const phi = Math.atan2(rise, W / 2);
  const slab = (W / 2 + o) / Math.cos(phi);
  const t = 0.55; // roof thickness
  const floorY = base + 1.2;
  const wallTex = useMemo(() => sidingTexture(siding, eave / 0.55, L / 0.55), [siding, eave, L]);
  const endTex = useMemo(() => sidingTexture(siding, rise / 0.55, W / 0.55), [siding, rise, W]);
  const gable = useMemo(() => {
    const s = new THREE.Shape([new THREE.Vector2(-W / 2, 0), new THREE.Vector2(W / 2, 0), new THREE.Vector2(0, rise)]);
    const g = new THREE.ExtrudeGeometry(s, { depth: 0.3, bevelEnabled: false });
    const uv = g.attributes.uv as THREE.BufferAttribute;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, (uv.getX(i) + W / 2) / W, uv.getY(i) / rise);
    return g;
  }, [W, rise]);
  const storeys = eave >= 14 ? 2 : 1;
  const storeyH = eave / storeys;
  const sideWins = openings(L, storeys === 1 ? 7 : 8.5, 3.5);
  const endWins = W >= 14 ? [-W / 4, W / 4] : [0];
  const doorX = sideWins.length > 1 ? (sideWins[0] + sideWins[1]) / 2 : 0;

  return (
    // rotation.y = angle maps the group's +x onto the long side (east = +x, north = -z).
    <group position={[rect.cx, 0, -rect.cy]} rotation={[0, rect.angle, 0]}>
      {/* foundation */}
      <mesh position={[0, base + 0.6, 0]} castShadow receiveShadow>
        <boxGeometry args={[L + 0.5, 1.2, W + 0.5]} />
        <meshStandardMaterial color={C.concrete} roughness={0.95} />
      </mesh>
      {/* walls */}
      <mesh position={[0, floorY + eave / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[L, eave, W]} />
        <meshStandardMaterial map={wallTex ?? undefined} color={wallTex ? "#ffffff" : siding} roughness={0.85} />
      </mesh>
      {/* gable ends */}
      {[1, -1].map((s) => (
        <mesh key={s} geometry={gable} position={[s * (L / 2) - (s > 0 ? 0.3 : 0), floorY + eave, 0]} rotation={[0, Math.PI / 2, 0]} castShadow>
          <meshStandardMaterial map={endTex ?? undefined} color={endTex ? "#ffffff" : siding} roughness={0.85} />
        </mesh>
      ))}
      {/* corner boards and frieze */}
      {[[1, 1], [1, -1], [-1, 1], [-1, -1]].map(([sx, sz], i) => (
        <mesh key={i} position={[sx * (L / 2), floorY + eave / 2, sz * (W / 2)]} castShadow>
          <boxGeometry args={[0.55, eave, 0.55]} />
          <meshStandardMaterial color={C.trim} />
        </mesh>
      ))}
      <mesh position={[0, floorY + eave - 0.4, 0]}>
        <boxGeometry args={[L + 0.2, 0.8, W + 0.2]} />
        <meshStandardMaterial color={C.trim} />
      </mesh>
      {/* roof slopes, ridge cap and fascia */}
      {[1, -1].map((s) => {
        const zc = (s * (W / 2 + o)) / 2;
        const yc = floorY + ridge - ((W / 2 + o) / 2) * Math.tan(phi) + t / 2;
        return (
          <group key={s}>
            <mesh position={[0, yc, zc]} rotation={[s * phi, 0, 0]} castShadow receiveShadow>
              <boxGeometry args={[L + 2 * o, t, slab]} />
              <meshStandardMaterial color={roof} roughness={0.75} />
            </mesh>
            <mesh position={[0, yc - (slab / 2) * Math.sin(phi) - 0.15, s * (W / 2 + o) - s * 0.1]} castShadow>
              <boxGeometry args={[L + 2 * o + 0.1, 0.7, 0.25]} />
              <meshStandardMaterial color={C.trim} />
            </mesh>
          </group>
        );
      })}
      <mesh position={[0, floorY + ridge + t, 0]} castShadow>
        <boxGeometry args={[L + 2 * o, 0.45, 0.9]} />
        <meshStandardMaterial color={roof} roughness={0.6} />
      </mesh>
      {/* windows on the long sides, per storey */}
      {[1, -1].flatMap((s) =>
        Array.from({ length: storeys }, (_, k) =>
          sideWins.map((x, i) =>
            door && s === 1 && k === 0 && Math.abs(x - doorX) < 2.5 ? null : (
              <Window key={`${s}-${k}-${i}`} x={x} y={floorY + k * storeyH + storeyH * 0.55} z={s * (W / 2 + 0.05)} rot={s > 0 ? 0 : Math.PI} />
            ),
          ),
        ),
      )}
      {/* windows on the gable ends */}
      {[1, -1].flatMap((s) =>
        Array.from({ length: storeys }, (_, k) =>
          endWins.map((z, i) => (
            <Window key={`e${s}-${k}-${i}`} x={s * (L / 2 + 0.05)} y={floorY + k * storeyH + storeyH * 0.55} z={z} rot={(s * Math.PI) / 2} />
          )),
        ),
      )}
      {rise > 6 && <Window x={s0(L)} y={floorY + eave + rise * 0.38} z={0} w={2} h={2.4} rot={Math.PI / 2} />}
      {door && (
        <group position={[doorX, 0, W / 2]}>
          <mesh position={[0, floorY + 3.6, 0.12]} castShadow>
            <boxGeometry args={[3.6, 7.4, 0.35]} />
            <meshStandardMaterial color={C.trim} />
          </mesh>
          <mesh position={[0, floorY + 3.45, 0.25]}>
            <boxGeometry args={[3, 6.9, 0.2]} />
            <meshStandardMaterial color={C.door} roughness={0.5} />
          </mesh>
          <mesh position={[0, base + 0.5, 2]} castShadow receiveShadow>
            <boxGeometry args={[5, 1, 3.6]} />
            <meshStandardMaterial color={C.concrete} />
          </mesh>
          {/* small shed roof over the door */}
          <mesh position={[0, floorY + 8.4, 1.4]} rotation={[0.35, 0, 0]} castShadow>
            <boxGeometry args={[5.2, 0.35, 3.2]} />
            <meshStandardMaterial color={roof} />
          </mesh>
        </group>
      )}
      {heatPump && (
        <mesh position={[-L / 2 - 1.3, base + 1.6, -W / 4]} castShadow>
          <boxGeometry args={[2.2, 2.2, 3]} />
          <meshStandardMaterial color="#E9ECEC" roughness={0.4} />
        </mesh>
      )}
    </group>
  );
}
/** x of the attic vent window on the east gable end. */
const s0 = (L: number) => L / 2 + 0.05;

/** Irregular footprints: walls with siding, a parapet and a flat roof. */
function FlatBuilding({ poly, height, base }: { poly: Poly; height: number; base: number }) {
  const shape = useMemo(() => toShape(poly), [poly]);
  const walls = useMemo(() => new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false }), [shape, height]);
  const cap = useMemo(() => new THREE.ExtrudeGeometry(shape, { depth: 0.8, bevelEnabled: false }), [shape]);
  const tex = useMemo(() => {
    const t = sidingTexture(C.houseSiding, height / 0.55, 1);
    if (t) t.repeat.set(0.05, height / 0.55 / 4);
    return t;
  }, [height]);
  const wins = useMemo(() => {
    const ring = poly[0];
    let signed = 0;
    for (let i = 0; i < ring.length; i++) {
      const [x1, y1] = ring[i];
      const [x2, y2] = ring[(i + 1) % ring.length];
      signed += x1 * y2 - x2 * y1;
    }
    const ccw = signed > 0;
    const storeys = height >= 14 ? 2 : 1;
    const out: { x: number; z: number; y: number; rot: number }[] = [];
    for (let i = 0; i < ring.length - 1; i++) {
      const [x1, y1] = ring[i];
      const [x2, y2] = ring[i + 1];
      const len = Math.hypot(x2 - x1, y2 - y1);
      if (len < 7) continue;
      const ux = (x2 - x1) / len;
      const uy = (y2 - y1) / len;
      const nx = ccw ? uy : -uy; // outward normal (local x, north)
      const ny = ccw ? -ux : ux;
      for (const t of openings(len, 8.5, 3)) {
        const px = (x1 + x2) / 2 + ux * t + nx * 0.05;
        const py = (y1 + y2) / 2 + uy * t + ny * 0.05;
        for (let k = 0; k < storeys; k++)
          out.push({ x: px, z: -py, y: base + 1 + k * (height / storeys) + (height / storeys) * 0.5, rot: Math.atan2(nx, -ny) });
      }
    }
    return out;
  }, [poly, height, base]);
  return (
    <>
    {wins.map((w, i) => (
      <Window key={i} x={w.x} y={w.y} z={w.z} rot={w.rot} />
    ))}
    <group rotation={[-Math.PI / 2, 0, 0]} position={[0, base, 0]}>
      <mesh geometry={walls} castShadow receiveShadow>
        <meshStandardMaterial map={tex ?? undefined} color={tex ? "#ffffff" : C.houseSiding} roughness={0.85} />
      </mesh>
      <mesh geometry={cap} position={[0, 0, height]} castShadow>
        <meshStandardMaterial color={C.houseRoof} roughness={0.8} />
      </mesh>
    </group>
    </>
  );
}

function rectFromRing(r: Ring): OrientedRect {
  const [a, b, c] = r;
  const l1 = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const l2 = Math.hypot(c[0] - b[0], c[1] - b[1]);
  const cx = r.slice(0, 4).reduce((s, p) => s + p[0], 0) / 4;
  const cy = r.slice(0, 4).reduce((s, p) => s + p[1], 0) / 4;
  const ang = l1 >= l2 ? Math.atan2(b[1] - a[1], b[0] - a[0]) : Math.atan2(c[1] - b[1], c[0] - b[0]);
  return { cx, cy, length: Math.max(l1, l2), width: Math.min(l1, l2), angle: ang, fill: 1 };
}

export default function Adu3D({ plan, label }: { plan: PlanData; label: string }) {
  const reduceMotion = useReducedMotion();
  const controls = useRef<OrbitControlsImpl>(null);

  const { span, center } = useMemo(() => {
    const [a, b, c, d] = bboxOf(plan.lotLocal.flatMap((p) => p[0]));
    return { span: Math.max(c - a, d - b, 50), center: [(a + c) / 2, (b + d) / 2] as XY };
  }, [plan.lotLocal]);

  const houses = useMemo(
    () =>
      plan.buildingsLocal.map((polys) => {
        const ring = polys[0]?.[0] ?? [];
        const rect = orientedRect(ring);
        const area = ringArea(ring);
        // No heights in the data: sheds and garages low, small houses 1.5 storeys, others 2 storeys.
        const ridge = area < 450 ? 13 : area < 900 ? 19 : ASSUMED_BUILDING_HEIGHT_FT;
        const eave = area < 450 ? 8 : area < 900 ? 11 : ridge - Math.min(8, (rect?.width ?? 24) * 0.3);
        return { polys, ridge, eave, rect: rect && rect.fill > 0.86 && rect.width >= 8 ? rect : null };
      }),
    [plan.buildingsLocal],
  );
  const adu = useMemo(() => (plan.aduLocal && plan.aduLocal.length >= 4 ? rectFromRing(plan.aduLocal) : null), [plan.aduLocal]);
  const aduH = plan.aduHeightFt ?? 18;
  const aduEave = aduH >= 18 ? 10 : 8.5;

  const rotate = (delta: number) => {
    const c = controls.current;
    if (!c) return;
    c.setAzimuthalAngle(c.getAzimuthalAngle() + delta);
    c.update();
  };

  // Frame the buildings and the ADU, not the whole lot: long lots otherwise shrink everything.
  const { fspan, fcenter } = useMemo(() => {
    const pts = [...plan.buildingsLocal.flatMap((b) => b.flatMap((p) => p[0])), ...(plan.aduLocal ?? [])];
    if (pts.length === 0) return { fspan: span, fcenter: center };
    const [a, b, c, d] = bboxOf(pts);
    return { fspan: Math.min(span, Math.max(c - a, d - b, 40) * 1.25), fcenter: [(a + c) / 2, (b + d) / 2] as XY };
  }, [plan.buildingsLocal, plan.aduLocal, span, center]);
  const sun: [number, number, number] = [span * 0.9, span * 1.4, span * 0.5];
  const target: [number, number, number] = [fcenter[0], 5, -fcenter[1]];

  return (
    <div className="plan-canvas">
      <div role="img" aria-label={label} style={{ position: "absolute", inset: 0 }}>
        <Canvas
          frameloop="demand"
          shadows="soft"
          dpr={[1, 2]}
          camera={{ position: [fcenter[0] + fspan * 0.62, fspan * 0.42, -fcenter[1] + fspan * 0.86], fov: 38, near: 0.5, far: 20000 }}
          gl={{ preserveDrawingBuffer: true, antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05 }}
        >
          <Sky distance={4500} sunPosition={sun} turbidity={4} rayleigh={0.6} mieCoefficient={0.004} mieDirectionalG={0.85} />
          <hemisphereLight args={["#eef4ff", "#7d8b74", 0.9]} />
          <directionalLight
            position={[center[0] + sun[0], sun[1], -center[1] + sun[2]]}
            target-position={target}
            intensity={2.2}
            castShadow
            shadow-mapSize={[2048, 2048]}
            shadow-bias={-0.0004}
            shadow-normalBias={0.04}
            shadow-camera-left={-span}
            shadow-camera-right={span}
            shadow-camera-top={span}
            shadow-camera-bottom={-span}
            shadow-camera-far={span * 6}
          />
          {/* surroundings, lawn, buildable area */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[center[0], -0.05, -center[1]]} receiveShadow>
            <planeGeometry args={[span * 16, span * 16, 1, 1]} />
            <meshStandardMaterial color={C.groundOut} roughness={1} />
          </mesh>
          <Flat polys={plan.lotLocal} y={0.02} color={C.lawn} />
          {plan.buildableLocal && <Flat polys={plan.buildableLocal} y={0.06} color={C.buildable} opacity={0.38} />}
          {plan.lotLocal.map((p, i) => (
            <Line key={`lot${i}`} points={ringTo3(p[0], 0.12)} color={C.lawnEdge} lineWidth={2.5} />
          ))}
          {plan.buildableLocal?.map((p, i) => (
            <Line key={`b${i}`} points={ringTo3(p[0], 0.14)} color="#9A6F0B" lineWidth={1.5} dashed dashSize={2} gapSize={1.4} />
          ))}
          <ContactShadows position={[center[0], 0.1, -center[1]]} scale={span * 1.6} blur={2.4} far={30} opacity={0.35} frames={1} />

          {/* existing buildings */}
          {houses.map((h, i) =>
            h.rect ? (
              <GableBuilding
                key={i}
                rect={h.rect}
                eave={h.eave}
                ridge={h.ridge}
                siding={C.houseSiding}
                roof={C.houseRoof}
                base={0}
                door={h.ridge > 14}
              />
            ) : (
              h.polys.map((p, j) => <FlatBuilding key={`${i}-${j}`} poly={p} height={h.ridge - 3} base={0} />)
            ),
          )}

          {/* the ADU */}
          {adu && (
            <>
              <GableBuilding rect={adu} eave={aduEave} ridge={aduH - 1.2} siding={C.aduSiding} roof={C.aduRoof} base={0} door heatPump />
            </>
          )}

          <OrbitControls
            ref={controls}
            makeDefault
            target={target}
            enableDamping={!reduceMotion}
            maxPolarAngle={Math.PI / 2.1}
            minDistance={fspan * 0.3}
            maxDistance={span * 4}
          />
        </Canvas>
      </div>
      {adu && (
        <p className="label-3d">
          ADU {Math.round(adu.length)}′ × {Math.round(adu.width)}′, {aduH} ft high
        </p>
      )}
      <div className="controls-3d" role="group" aria-label="3D view controls">
        <button type="button" onClick={() => rotate(-Math.PI / 8)} aria-label="Rotate left">
          ⟲
        </button>
        <button type="button" onClick={() => rotate(Math.PI / 8)} aria-label="Rotate right">
          ⟳
        </button>
        <button type="button" onClick={() => controls.current?.reset()}>
          Reset
        </button>
      </div>
    </div>
  );
}
