"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { sqft } from "@/lib/format";
import { ASSUMED_BUILDING_HEIGHT_FT, type PlanData } from "@/lib/plan";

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
    ? `An example ${sqft(plan.aduSqft)} ADU is drawn in solid yellow.`
    : (plan.aduMissingReason ?? "");
  const description = [
    "Your lot outlined in dark grey, existing buildings in light grey.",
    plan.buildableGeo
      ? `The area where an ADU could go, about ${sqft(buildableSqft)}, is shaded yellow with a dashed edge.`
      : "No buildable area is shown.",
    aduText,
  ].join(" ");

  return (
    <section className="plan" aria-label="Your lot">
      <div className="plan-frame">
        <div className="plan-tabs" role="group" aria-label="Choose a view">
          <button type="button" aria-pressed={view === "map"} onClick={() => setView("map")}>
            Site plan
          </button>
          <button type="button" aria-pressed={view === "3d"} onClick={() => setView("3d")}>
            3D view
          </button>
        </div>
        {view === "map" ? (
          <LotMap plan={plan} label={`Map of your lot. ${description}`} />
        ) : (
          <Adu3D plan={plan} label={`3D model of your lot. ${description} Drag to turn the view.`} />
        )}
        <p className="plan-note">
          {view === "map"
            ? "Lot lines come from city tax maps, not a survey."
            : `Drag or use the buttons to turn the view. Existing buildings are shown at an assumed ${ASSUMED_BUILDING_HEIGHT_FT} ft. ` +
              (plan.aduHeightFt
                ? `The ADU is shown ${plan.aduHeightFt} ft tall${maxHeightFt ? `; the limit here is ${maxHeightFt} ft` : ""}.`
                : "")}
        </p>
      </div>

      <ul className="legend" aria-label="What the drawing shows">
        <li>
          <span className="swatch lot" aria-hidden="true" />
          <span>
            <strong>Your lot</strong>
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
            <strong>Where an ADU could go</strong>
            <span className="sub">
              {plan.buildableGeo
                ? `About ${sqft(buildableSqft)} after setbacks`
                : "None found on this lot. See “Where would it go?” below."}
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
                  ? "Drawn smaller than the maximum because the full size does not fit."
                  : "The largest footprint allowed, placed to show it fits. Not a site plan."
                : plan.aduMissingReason}
            </span>
          </span>
        </li>
      </ul>
    </section>
  );
}
