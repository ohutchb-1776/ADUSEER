"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { sqft } from "@/lib/format";
import type { PlanData } from "@/lib/plan";

const Loading = () => <div className="plan-canvas" aria-busy="true" />;
const LotMap = dynamic(() => import("./LotMap"), { ssr: false, loading: Loading });
const Adu3D = dynamic(() => import("./Adu3D"), { ssr: false, loading: Loading });

interface Props {
  plan: PlanData;
  buildableSqft: number | null;
  maxHeightFt: number | null;
}

/** The lot drawing: a map (default) or a 3D view, with a legend that doubles as a text description. */
export default function LotPlan({ plan, buildableSqft, maxHeightFt }: Props) {
  const [view, setView] = useState<"map" | "3d">("map");

  const aduText = plan.aduSqft
    ? `Example ${sqft(plan.aduSqft)} ADU in solid amber.`
    : (plan.aduMissingReason ?? "");
  const description = [
    "Lot outlined, existing buildings in grey.",
    plan.buildableGeo
      ? `Buildable area, ${sqft(buildableSqft)}, shaded amber with a dashed edge.`
      : "No buildable area.",
    aduText,
  ].join(" ");

  return (
    <div className="plan">
      <div className="plan-frame">
        <div className="plan-tabs" role="group" aria-label="View">
          <button type="button" aria-pressed={view === "map"} onClick={() => setView("map")}>
            Plan
          </button>
          <button type="button" aria-pressed={view === "3d"} onClick={() => setView("3d")}>
            3D
          </button>
        </div>
        {view === "map" ? (
          <LotMap plan={plan} label={`Lot map. ${description}`} />
        ) : (
          <Adu3D plan={plan} label={`3D model of the lot. ${description} Drag to rotate.`} />
        )}
        <p className="plan-note">
          {view === "map"
            ? "Lot lines from city tax maps. Not a survey."
            : "Drag to rotate. Existing building heights estimated from footprint. " +
              (plan.aduHeightFt
                ? `ADU ${plan.aduHeightFt} ft${maxHeightFt ? `, limit ${maxHeightFt} ft` : ""}.`
                : "")}
        </p>
      </div>

      <ul className="legend" aria-label="Legend">
        <li>
          <span className="swatch lot" aria-hidden="true" />
          <span>
            <strong>Lot</strong>
          </span>
        </li>
        <li>
          <span className="swatch building" aria-hidden="true" />
          <span>
            <strong>Existing buildings</strong>
          </span>
        </li>
        <li>
          <span className="swatch buildable" aria-hidden="true" />
          <span>
            <strong>Buildable area</strong>
            <span className="sub">
              {plan.buildableGeo
                ? `${sqft(buildableSqft)} after setbacks`
                : "None"}
            </span>
          </span>
        </li>
        <li>
          <span className="swatch adu" aria-hidden="true" />
          <span>
            <strong>{plan.aduSqft ? `Example ADU, ${sqft(plan.aduSqft)}` : "Example ADU"}</strong>
            <span className="sub">
              {plan.aduSqft
                ? plan.aduReduced
                  ? "Reduced: maximum size does not fit"
                  : "Maximum footprint, placed to show fit"
                : plan.aduMissingReason}
            </span>
          </span>
        </li>
      </ul>
    </div>
  );
}
