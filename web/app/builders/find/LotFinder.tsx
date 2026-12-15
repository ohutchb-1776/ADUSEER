"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useId, useMemo, useState } from "react";
import {
  AVOID_FLAGS, DEFAULT_FILTERS, SORTS, filterLots, filtersFromQuery, filtersToQuery, finderCsv, parseFinderTable,
  zoneOptions, type FinderFilters, type FinderLot, type PermitStatusId, type SortId,
} from "@/lib/finder";
import { PERMIT_STATUS_TEXT } from "@/lib/lot-summary";

const FinderMap = dynamic(() => import("@/components/FinderMap"), { ssr: false });

const PAGE = 50;
const NO_LOTS: FinderLot[] = [];
const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const n = (v: number | null, unit = "") => (v == null ? "–" : `${int.format(v)}${unit}`);
const FLAG_TEXT: Record<string, string> = {
  shoreland: "Shoreland", historic: "Historic", flood: "Flood", island: "Island", resource_protection: "Resource protection",
  site_plan: "Site plan review",
};
const STATUSES: PermitStatusId[] = ["ready_to_design", "needs_info", "likely_blocked"];

type Load = { step: "loading" } | { step: "error" } | { step: "ready"; lots: FinderLot[]; generatedAt: string };

function NumberField({ id, label, hint, value, onChange, step }: {
  id: string; label: string; hint?: string; value: number | null; onChange: (v: number | null) => void; step: number;
}) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {hint && <span className="hint">{hint}</span>}
      <input id={id} type="number" inputMode="numeric" min={0} step={step} value={value ?? ""}
        onChange={(e) => onChange(e.target.value === "" ? null : Math.max(0, Number(e.target.value)))} />
    </div>
  );
}

export default function LotFinder() {
  const id = useId();
  const [load, setLoad] = useState<Load>({ step: "loading" });
  // Filters start from the page URL, so a search can be bookmarked or shared.
  const params = useSearchParams();
  const [f, setF] = useState<FinderFilters>(() => filtersFromQuery(params.toString()));
  const [shown, setShown] = useState(PAGE);

  useEffect(() => {
    fetch("/data/finder.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((d) => setLoad({ step: "ready", ...parseFinderTable(d) }))
      .catch(() => setLoad({ step: "error" }));
  }, []);

  useEffect(() => {
    const q = filtersToQuery(f);
    window.history.replaceState(null, "", q ? `?${q}` : window.location.pathname);
  }, [f]);

  const lots = load.step === "ready" ? load.lots : NO_LOTS;
  const zones = useMemo(() => zoneOptions(lots), [lots]);
  const matches = useMemo(() => filterLots(lots, f), [lots, f]);
  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const l of matches) if (l.permit_status) c[l.permit_status] = (c[l.permit_status] ?? 0) + 1;
    return c;
  }, [matches]);

  const set = <K extends keyof FinderFilters>(k: K, v: FinderFilters[K]) => {
    setF((prev) => ({ ...prev, [k]: v }));
    setShown(PAGE);
  };
  const toggle = <K extends "zones" | "statuses" | "avoid">(k: K, v: string) => {
    const cur = f[k] as string[];
    set(k, (cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v]) as FinderFilters[K]);
  };

  const exportCsv = () => {
    const blob = new Blob([finderCsv(matches, window.location.origin)], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `portland-lots-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  if (load.step === "error") {
    return (
      <div className="caution" role="alert">
        The lot list didn’t load. Check your connection and reload the page.
      </div>
    );
  }

  return (
    <div className="finder">
      <form className="finder-filters" aria-label="Filter lots" onSubmit={(e) => e.preventDefault()}>
        <div className="field">
          <label htmlFor={`${id}-street`}>Street</label>
          <input id={`${id}-street`} type="search" value={f.street} placeholder="e.g. Forest Ave" autoComplete="off"
            onChange={(e) => set("street", e.target.value)} />
        </div>

        <fieldset>
          <legend>Zone</legend>
          <div className="chips">
            {zones.slice(0, 12).map(({ zone, count }) => (
              <label key={zone} className="chip">
                <input type="checkbox" checked={f.zones.includes(zone)} onChange={() => toggle("zones", zone)} />
                {zone} <span className="sub">{int.format(count)}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="field">
          <label htmlFor={`${id}-area`}>Where</label>
          <select id={`${id}-area`} value={f.area} onChange={(e) => set("area", e.target.value as FinderFilters["area"])}>
            <option value="any">Mainland and islands</option>
            <option value="mainland">Mainland only</option>
            <option value="islands">Islands only</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor={`${id}-use`}>Lot</label>
          <select id={`${id}-use`} value={f.landUse} onChange={(e) => set("landUse", e.target.value as FinderFilters["landUse"])}>
            <option value="any">Built or vacant</option>
            <option value="built">Has a house</option>
            <option value="vacant">Vacant land</option>
          </select>
        </div>

        <label className="field consent">
          <input type="checkbox" checked={f.detachedOnly} onChange={(e) => set("detachedOnly", e.target.checked)} />
          <span>A detached ADU likely fits</span>
        </label>

        <NumberField id={`${id}-minb`} label="Buildable area at least (sq ft)" value={f.minBuildable} step={100}
          onChange={(v) => set("minBuildable", v)} />
        <NumberField id={`${id}-minf`} label="ADU footprint at least (sq ft)" hint="One story" value={f.minFootprint} step={50}
          onChange={(v) => set("minFootprint", v)} />
        <NumberField id={`${id}-cost`} label="Detached ADU cost at most ($)" value={f.maxCost} step={10000}
          onChange={(v) => set("maxCost", v)} />
        <NumberField id={`${id}-units`} label="More homes allowed, at least" hint="ADUs plus extra principal homes"
          value={f.minAdditionalUnits} step={1} onChange={(v) => set("minAdditionalUnits", v)} />

        <fieldset>
          <legend>Permit status</legend>
          {STATUSES.map((s) => (
            <label key={s} className="field consent">
              <input type="checkbox" checked={f.statuses.includes(s)} onChange={() => toggle("statuses", s)} />
              <span>{PERMIT_STATUS_TEXT[s]}</span>
            </label>
          ))}
        </fieldset>

        <fieldset>
          <legend>Skip lots with</legend>
          {AVOID_FLAGS.map((a) => (
            <label key={a.id} className="field consent">
              <input type="checkbox" checked={f.avoid.includes(a.id)} onChange={() => toggle("avoid", a.id)} />
              <span>{a.label}</span>
            </label>
          ))}
          <label className="field consent">
            <input type="checkbox" checked={f.avoidHighLedge} onChange={(e) => set("avoidHighLedge", e.target.checked)} />
            <span>High ledge risk</span>
          </label>
          <label className="field consent">
            <input type="checkbox" checked={f.avoidSteep} onChange={(e) => set("avoidSteep", e.target.checked)} />
            <span>Moderate or steep slope</span>
          </label>
          <label className="field consent">
            <input type="checkbox" checked={f.craneOnly} onChange={(e) => set("craneOnly", e.target.checked)} />
            <span>No truck or crane access</span>
          </label>
        </fieldset>

        <button type="button" className="btn secondary" onClick={() => { setF(DEFAULT_FILTERS); setShown(PAGE); }}>
          Clear filters
        </button>
      </form>

      <section className="finder-results" aria-labelledby={`${id}-count`} aria-busy={load.step === "loading"}>
        <div className="results-head">
          <h2 id={`${id}-count`} aria-live="polite">
            {load.step === "loading"
              ? "Loading every Portland lot…"
              : `${int.format(matches.length)} of ${int.format(lots.length)} lots match`}
          </h2>
          <div className="finder-actions">
            <label htmlFor={`${id}-sort`} className="sub">Sort</label>
            <select id={`${id}-sort`} value={f.sort} onChange={(e) => set("sort", e.target.value as SortId)}>
              {Object.entries(SORTS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
            <button type="button" className="btn secondary" onClick={exportCsv} disabled={!matches.length}>
              Export CSV
            </button>
          </div>
        </div>
        {load.step === "ready" && (
          <p className="sub">
            {STATUSES.map((s) => `${int.format(counts[s] ?? 0)} ${PERMIT_STATUS_TEXT[s].toLowerCase()}`).join(" · ")}
          </p>
        )}

        <FinderMap lots={matches} />

        {load.step === "ready" && matches.length === 0 && (
          <div className="search-empty" role="note">
            <p>No lots match. Loosen a filter, or clear them all.</p>
          </div>
        )}
        {matches.length > 0 && (
          <div className="table-scroll">
            <table className="data precheck finder-table">
              <caption>Open a lot for the full pre-check, site plan and share link.</caption>
              <thead>
                <tr>
                  <th scope="col">Address</th>
                  <th scope="col">Zone</th>
                  <th scope="col">Buildable</th>
                  <th scope="col">ADU footprint</th>
                  <th scope="col">More homes</th>
                  <th scope="col">Detached ADU</th>
                  <th scope="col">Permit status</th>
                  <th scope="col">Notes</th>
                </tr>
              </thead>
              <tbody>
                {matches.slice(0, shown).map((l) => (
                  <tr key={l.lot_id} data-testid="finder-row">
                    <th scope="row">
                      <Link href={`/lot/${l.lot_id}`}>{l.address}</Link>
                      {l.land_area && l.land_area !== "Mainland" && <span className="sub">{l.land_area}</span>}
                    </th>
                    <td data-label="Zone">{l.zone ?? "–"}</td>
                    <td data-label="Buildable">{n(l.buildable_sqft, " sq ft")}</td>
                    <td data-label="ADU footprint">{n(l.max_adu_footprint_sqft, " sq ft")}</td>
                    <td data-label="More homes">{n(l.additional_units)}</td>
                    <td data-label="Detached ADU">
                      {l.detached_ok ? (
                        <>
                          {l.detached_cost != null ? usd.format(l.detached_cost) : "Fits"}
                          {l.detached_payback_yrs != null && <span className="sub">{l.detached_payback_yrs} yr payback</span>}
                        </>
                      ) : (
                        <span className="sub">Doesn’t fit</span>
                      )}
                    </td>
                    <td data-label="Permit status">
                      {l.permit_status ? (
                        <span className={`status-chip ${l.permit_status}`}>{PERMIT_STATUS_TEXT[l.permit_status]}</span>
                      ) : (
                        "–"
                      )}
                    </td>
                    <td data-label="Notes">
                      {[...l.flags.map((x) => FLAG_TEXT[x] ?? x), l.ledge === "high" ? "High ledge" : null,
                        l.slope === "steep" ? "Steep" : l.slope === "moderate" ? "Sloped" : null,
                        l.nearby_adus ? `${l.nearby_adus} ADUs nearby` : null].filter(Boolean).join(" · ") || "–"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {matches.length > shown && (
          <button type="button" className="btn secondary" onClick={() => setShown((s) => s + PAGE)}>
            Show {Math.min(PAGE, matches.length - shown)} more
          </button>
        )}
        {load.step === "ready" && (
          <p className="plan-note">
            Estimates from city and state data, {load.generatedAt.slice(0, 10)}. Costs are for a 600 sq ft one-bedroom
            detached ADU. Verify every lot with Portland Permitting &amp; Inspections.
          </p>
        )}
      </section>
    </div>
  );
}
