"use client";

import { useState } from "react";
import type { SitePlanInput } from "@/lib/site-plan-pdf";

/** Draws the preliminary site plan PDF in the browser (jsPDF is loaded only when clicked). */
export default function SitePlanButton({ input }: { input: Omit<SitePlanInput, "url"> }) {
  const [state, setState] = useState<"idle" | "working" | "error">("idle");
  const onClick = async () => {
    setState("working");
    try {
      const [{ jsPDF }, { buildSitePlanPdf }] = await Promise.all([import("jspdf"), import("@/lib/site-plan-pdf")]);
      buildSitePlanPdf(jsPDF, { ...input, url: window.location.href.split("#")[0] }).save(`site-plan-${input.lotId}.pdf`);
      setState("idle");
    } catch {
      setState("error");
    }
  };
  return (
    <>
      <button type="button" className="btn" onClick={onClick} disabled={state === "working"}>
        {state === "working" ? "Drawing PDF…" : "Download site plan PDF"}
      </button>
      {state === "error" && (
        <p className="field-error" role="alert">
          The PDF couldn’t be drawn in this browser. Try again, or request the full packet below.
        </p>
      )}
    </>
  );
}
