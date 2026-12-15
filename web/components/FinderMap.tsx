"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import * as maplibregl from "maplibre-gl";
import type { StyleSpecification } from "maplibre-gl";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { FinderLot } from "@/lib/finder";

const STYLE_URL = process.env.NEXT_PUBLIC_MAP_STYLE_URL || "https://tiles.openfreemap.org/styles/positron";
const STYLE_TIMEOUT_MS = 8000;
maplibregl.setWorkerUrl("/vendor/maplibre-gl-worker.mjs");

const PLAIN_STYLE: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "background", type: "background", paint: { "background-color": "#DDE3E6" } }],
};
// Mainland Portland and Peaks Island.
const CITY_BOUNDS: [number, number, number, number] = [-70.34, 43.62, -70.18, 43.71]; // zoom out for the outer islands
const STATUS_COLOR = ["match", ["get", "s"], "ready_to_design", "#1D4B3C", "needs_info", "#EDB22A", "likely_blocked", "#A3261B", "#5E6E78"];

function toGeoJSON(lots: readonly FinderLot[]) {
  return {
    type: "FeatureCollection" as const,
    features: lots.flatMap((l) =>
      l.lon == null || l.lat == null
        ? []
        : [{ type: "Feature" as const, properties: { id: l.lot_id, a: l.address, s: l.permit_status ?? "" },
            geometry: { type: "Point" as const, coordinates: [l.lon, l.lat] } }],
    ),
  };
}

/** Matching lots as dots coloured by permit status. Click a dot to open the lot. */
export default function FinderMap({ lots }: { lots: readonly FinderLot[] }) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const lotsRef = useRef(lots);
  const router = useRouter();
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!container.current) return;
    const plain = STYLE_URL === "none";
    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: container.current,
        style: plain ? PLAIN_STYLE : STYLE_URL,
        bounds: CITY_BOUNDS,
        attributionControl: { compact: true },
        cooperativeGestures: true,
      });
    } catch {
      queueMicrotask(() => setNotice("This browser could not draw the map. The list below has every match."));
      return;
    }
    mapRef.current = map;
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    let styleLoaded = false;
    let fellBack = plain;
    const fallBack = () => {
      if (fellBack) return;
      fellBack = true;
      setNotice("The street map did not load, so lots are drawn on a plain background.");
      map.setStyle(PLAIN_STYLE);
    };
    const timer = setTimeout(() => !styleLoaded && fallBack(), STYLE_TIMEOUT_MS);
    map.on("style.load", () => {
      styleLoaded = true;
      if (!map.getSource("lots")) {
        map.addSource("lots", { type: "geojson", data: toGeoJSON(lotsRef.current) });
        map.addLayer({
          id: "lots",
          type: "circle",
          source: "lots",
          paint: {
            "circle-radius": ["interpolate", ["linear"], ["zoom"], 11, 2, 15, 5, 18, 8],
            "circle-color": STATUS_COLOR as unknown as string,
            "circle-stroke-color": "#FFFFFF",
            "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 11, 0, 15, 1],
          },
        });
      }
    });
    map.on("error", () => {
      if (!styleLoaded) fallBack();
    });
    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });
    map.on("mouseenter", "lots", (e) => {
      map.getCanvas().style.cursor = "pointer";
      const f = e.features?.[0];
      if (f) popup.setLngLat(e.lngLat).setText(String(f.properties?.a ?? "")).addTo(map);
    });
    map.on("mouseleave", "lots", () => {
      map.getCanvas().style.cursor = "";
      popup.remove();
    });
    map.on("click", "lots", (e) => {
      const id = e.features?.[0]?.properties?.id;
      if (id) router.push(`/lot/${encodeURIComponent(String(id))}`);
    });
    const observer = new ResizeObserver(() => map.resize());
    observer.observe(container.current);
    return () => {
      clearTimeout(timer);
      observer.disconnect();
      map.remove();
      mapRef.current = null;
    };
  }, [router]);

  useEffect(() => {
    lotsRef.current = lots;
    const src = mapRef.current?.getSource("lots") as maplibregl.GeoJSONSource | undefined;
    src?.setData(toGeoJSON(lots));
  }, [lots]);

  return (
    <>
      <div className="finder-map">
        <div ref={container} role="img" aria-label={`Map of ${lots.length} matching lots`} style={{ position: "absolute", inset: 0 }} />
      </div>
      <p className="finder-legend">
        <span className="dot ready_to_design" /> Ready to design <span className="dot needs_info" /> Needs info{" "}
        <span className="dot likely_blocked" /> Likely blocked
      </p>
      <p className="plan-status" role="status">
        {notice ?? ""}
      </p>
    </>
  );
}
