"use client";

import { useId, useState } from "react";
import PrecheckTable from "@/components/PrecheckTable";
import { getAddressIndex, getLotReport } from "@/lib/client-data";
import { MAX_ADDRESSES, rowsToCsv, summarizeLot, type CheckRow } from "@/lib/lot-summary";
import { matchAddress } from "@/lib/search";

type State =
  | { step: "idle"; error?: string }
  | { step: "checking" }
  | { step: "done"; rows: CheckRow[] };

export default function BulkCheck() {
  const id = useId();
  const [text, setText] = useState("");
  const [state, setState] = useState<State>({ step: "idle" });

  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  const tooMany = lines.length > MAX_ADDRESSES;

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (lines.length === 0) return setState({ step: "idle", error: "Paste at least one address." });
    if (tooMany) return setState({ step: "idle", error: `Paste ${MAX_ADDRESSES} addresses or fewer. Split longer lists into batches.` });
    setState({ step: "checking" });
    try {
      // NFR-4 / AC-46: match in the browser; only lot ids (never address text) go over the network.
      const index = await getAddressIndex();
      const rows: CheckRow[] = await Promise.all(
        lines.map(async (input): Promise<CheckRow> => {
          const entry = matchAddress(index, input);
          if (!entry) return { input, status: "unmatched" };
          const report = await getLotReport(entry.lot_id);
          if (!report) return { input, status: "unreadable", lot_id: entry.lot_id, address: entry.address };
          return { input, status: "matched", summary: summarizeLot(report) };
        }),
      );
      setState({ step: "done", rows });
    } catch {
      setState({ step: "idle", error: "The check didn’t run. Check your connection and try again." });
    }
  };

  const exportCsv = (rows: CheckRow[]) => {
    const blob = new Blob([rowsToCsv(rows, window.location.origin)], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `lot-precheck-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const rows = state.step === "done" ? state.rows : [];
  const matched = rows.flatMap((r) => (r.status === "matched" ? [{ input: r.input, summary: r.summary }] : []));
  const unmatched = rows.filter((r) => r.status === "unmatched");
  const unreadable = rows.flatMap((r) => (r.status === "unreadable" ? [r] : []));

  return (
    <>
      <form className="bulk-form" onSubmit={onSubmit} noValidate>
        <div className="field">
          <label htmlFor={`${id}-addresses`}>Addresses, one per line</label>
          <span className="hint" id={`${id}-hint`}>
            {lines.length} of {MAX_ADDRESSES}
          </span>
          <textarea
            id={`${id}-addresses`}
            name="addresses"
            rows={8}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={"29 Bowdoin St\n83 Columbia Rd, Portland, ME"}
            aria-invalid={tooMany || (state.step === "idle" && Boolean(state.error))}
            aria-describedby={`${id}-hint ${id}-error`}
          />
          <p className="field-error" id={`${id}-error`} role="alert">
            {state.step === "idle" ? (state.error ?? "") : ""}
          </p>
        </div>
        <button type="submit" className="btn" disabled={state.step === "checking"}>
          {state.step === "checking" ? "Checking…" : "Check addresses"}
        </button>
      </form>

      {state.step === "done" && (
        <section className="section" aria-labelledby={`${id}-results`}>
          <div className="results-head">
            <h2 id={`${id}-results`}>
              {matched.length} of {rows.length} {rows.length === 1 ? "address" : "addresses"} matched
            </h2>
            <button type="button" className="btn secondary" onClick={() => exportCsv(rows)}>
              Export CSV
            </button>
          </div>
          {matched.length > 0 && <PrecheckTable rows={matched} caption="Open a lot for the full pre-check, site plan and share link." />}

          {unmatched.length > 0 && (
            <div className="search-empty" role="note">
              <h3>Not found ({unmatched.length})</h3>
              <ul>
                {unmatched.map((r, i) => (
                  <li key={i}>{r.input}</li>
                ))}
              </ul>
              <p>
                We match on house number and street, like “29 Bowdoin St”. Check the spelling and make
                sure the lot is in the city of Portland (not South Portland or Westbrook). Our list covers only some lots so far.
              </p>
            </div>
          )}
          {unreadable.length > 0 && (
            <div className="caution" role="note">
              <strong>Found, but the report couldn’t be read</strong>
              <ul>
                {unreadable.map((r, i) => (
                  <li key={i}>{r.address}</li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
    </>
  );
}
