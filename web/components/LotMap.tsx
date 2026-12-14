"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import * as maplibregl from "maplibre-gl";
import type { StyleSpecification } from "maplibre-gl";
import { useEffect, useRef, useState } from "react";
import { bboxOf, polygonsOf } from "@/lib/geometry";
import type { PlanData } from "@/lib/plan";

/** Set NEXT_PUBLIC_MAP_STYLE_URL to use another basemap. Set it to "none" for a plain background. */
const STYLE_URL = process.env.NEXT_PUBLIC_MAP_STYLE_URL || "https://tiles.openfreemap.org/styles/positron";
const STYLE_TIMEOUT_MS = 8000;

// Copied there by scripts/copy-maplibre-worker.mjs (predev/prebuild).
maplibregl.setWorkerUrl("/vendor/maplibre-gl-worker.mjs");

/** Plain background used when the basemap cannot load. The lot still draws on top. */
const PLAIN_STYLE: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#DDE3E6" } }],
};

const COLORS = { granite: "#2B3135", paper: "#FFFFFF", building: "#C9D1D5", buoy: "#EDB22A", buoyDark: "#9A6F0B" };

function addLotLayers(map: maplibregl.Map, plan: PlanData) {
  const fc = (geoms: (PlanData["lotGeo"] | null)[]) => ({
    type: "FeatureCollection" as const,
    features: geoms.filter(Boolean).map((g) => ({ type: "Feature" as const, properties: {}, geometry: g! })),
  });
  map.addSource("lot", { type: "geojson", data: fc([plan.lotGeo]) });
  map.addSource("buildings", { type: "geojson", data: fc(plan.buildingsGeo) });
  map.addSource("buildable", { type: "geojson", data: fc([plan.buildableGeo]) });
  map.addSource("adu", { type: "geojson", data: fc([plan.aduGeo]) });

  map.addLayer({ id: "lot-fill", type: "fill", source: "lot", paint: { "fill-color": COLORS.paper, "fill-opacity": 0.85 } });
  map.addLayer({ id: "buildable-fill", type: "fill", source: "buildable", paint: { "fill-color": COLORS.buoy, "fill-opacity": 0.28 } });
  map.addLayer({
    id: "buildable-line",
    type: "line",
    source: "buildable",
    paint: { "line-color": COLORS.buoyDark, "line-width": 2, "line-dasharray": [2, 1.5] },
  });
  map.addLayer({ id: "buildings-fill", type: "fill", source: "buildings", paint: { "fill-color": COLORS.building } });
  map.addLayer({ id: "buildings-line", type: "line", source: "buildings", paint: { "line-color": COLORS.granite, "line-width": 1.5 } });
  map.addLayer({ id: "adu-fill", type: "fill", source: "adu", paint: { "fill-color": COLORS.buoy } });
  map.addLayer({ id: "adu-line", type: "line", source: "adu", paint: { "line-color": COLORS.granite, "line-width": 1.5 } });
  map.addLayer({ id: "lot-line", type: "line", source: "lot", paint: { "line-color": COLORS.granite, "line-width": 2.5 } });
}

export default function LotMap({ plan, label }: { plan: PlanData; label: string }) {
  const container = useRef<HTMLDivElement>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!container.current) return;
    const plain = STYLE_URL === "none";
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const [minX, minY, maxX, maxY] = bboxOf(polygonsOf(plan.lotGeo).flatMap((p) => p[0]));

    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: container.current,
        style: plain ? PLAIN_STYLE : STYLE_URL,
        bounds: [minX, minY, maxX, maxY],
        fitBoundsOptions: { padding: 48 },
        maxZoom: 21,
        attributionControl: { compact: true },
        cooperativeGestures: true, // one-finger scroll moves the page, not the map
        fadeDuration: reduceMotion ? 0 : 300,
      });
    } catch {
      // No WebGL: the legend and answers still describe the lot.
      queueMicrotask(() => setNotice("This browser could not draw the map. The legend and answers below still apply."));
      return;
    }
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");

    let styleLoaded = false;
    let fellBack = plain;
    const fallBack = () => {
      if (fellBack) return;
      fellBack = true;
      setNotice("The street map did not load, so your lot is drawn on a plain background.");
      map.setStyle(PLAIN_STYLE);
    };
    const timer = setTimeout(() => !styleLoaded && fallBack(), STYLE_TIMEOUT_MS);

    // Fires on the first style and again after a fallback setStyle(), which clears our layers.
    map.on("style.load", () => {
      styleLoaded = true;
      if (!map.getSource("lot")) addLotLayers(map, plan);
      map.resize();
      map.fitBounds([minX, minY, maxX, maxY], { padding: 48, animate: false });
    });
    // The container can change size after first paint (fonts, layout, rotation).
    const observer = new ResizeObserver(() => map.resize());
    observer.observe(container.current);
    map.on("error", (e: unknown) => {
      const sourceId = (e as { sourceId?: string }).sourceId;
      if (!styleLoaded) fallBack();
      else if (sourceId && !["lot", "buildings", "buildable", "adu"].includes(sourceId) && !fellBack) {
        // Basemap tiles failing after the style loaded: the lot layers are still fine.
        setNotice("Some street map tiles did not load. Your lot drawing is complete.");
      }
    });

    return () => {
      clearTimeout(timer);
      observer.disconnect();
      map.remove();
    };
  }, [plan]);

  return (
    <>
      <div className="plan-canvas">
        <div ref={container} role="img" aria-label={label} style={{ position: "absolute", inset: 0 }} />
      </div>
      <p className="plan-status" role="status">
        {notice ?? ""}
      </p>
    </>
  );
}
