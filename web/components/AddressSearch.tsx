"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { getAddressIndex } from "@/lib/client-data";
import type { AddressIndexEntry } from "@/lib/lot-report";
import { searchIndex } from "@/lib/search";

type Status = "idle" | "loading" | "ready" | "error";

/**
 * Address autocomplete following the WAI-ARIA 1.2 combobox pattern.
 * Suggestions are computed in the browser from the address index (fetched once, no query sent), so the typed
 * address never leaves the browser (spec NFR-4 / AC-26).
 */
export default function AddressSearch({ autoFocus = false }: { autoFocus?: boolean }) {
  const router = useRouter();
  const id = useId();
  const listId = `${id}-list`;
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<AddressIndexEntry[]>([]);
  const [status, setStatus] = useState<Status>("idle");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [notFound, setNotFound] = useState<string | null>(null);
  const requestSeq = useRef(0);

  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) return;
    const seq = ++requestSeq.current;
    const t = setTimeout(async () => {
      try {
        const index = await getAddressIndex();
        if (seq !== requestSeq.current) return;
        setResults(searchIndex(index, q, 8));
        setStatus("ready");
      } catch {
        if (seq === requestSeq.current) setStatus("error");
      }
    }, 150);
    return () => clearTimeout(t);
  }, [query]);

  const choose = (entry: AddressIndexEntry) => {
    setOpen(false);
    setQuery(entry.address);
    router.push(`/lot/${encodeURIComponent(entry.lot_id)}`);
  };

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    if (!q) return;
    if (active >= 0 && results[active]) return choose(results[active]);
    if (status === "ready" && results.length > 0) {
      const exact = results.find((r) => r.address.toLowerCase() === q.toLowerCase());
      if (exact || results.length === 1) return choose(exact ?? results[0]);
      setOpen(true);
      return;
    }
    if (status === "ready") setNotFound(q);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" && results.length) {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a + 1) % results.length);
    } else if (e.key === "ArrowUp" && results.length) {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a <= 0 ? results.length - 1 : a - 1));
    } else if (e.key === "Escape") {
      setOpen(false);
      setActive(-1);
    }
  };

  const showList = open && results.length > 0 && query.trim().length >= 2;
  const liveMessage =
    query.trim().length < 2
      ? ""
      : status === "ready"
        ? results.length
          ? `${results.length} matching address${results.length === 1 ? "" : "es"}. Use the arrow keys to choose.`
          : "No matching addresses."
        : "";

  return (
    <div className="search">
      <form onSubmit={onSubmit} role="search" aria-label="Find your lot">
        <div className="field">
          <label htmlFor={`${id}-input`}>Your Portland street address</label>
          <div className="search-row">
            <input
              id={`${id}-input`}
              type="text"
              role="combobox"
              aria-autocomplete="list"
              aria-expanded={showList}
              aria-controls={listId}
              aria-activedescendant={showList && active >= 0 ? `${id}-opt-${active}` : undefined}
              autoComplete="off"
              autoFocus={autoFocus}
              placeholder="e.g. 1 Example St"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setOpen(true);
                setActive(-1);
                setNotFound(null);
                if (e.target.value.trim().length < 2) {
                  setResults([]);
                  setStatus("idle");
                } else {
                  setStatus("loading");
                }
              }}
              onKeyDown={onKeyDown}
              onBlur={() => setTimeout(() => setOpen(false), 150)}
            />
            <button className="btn" type="submit">
              Check lot
            </button>
          </div>
        </div>
        <ul id={listId} role="listbox" aria-label="Matching addresses" className="search-options" hidden={!showList}>
          {results.map((r, i) => (
            <li
              key={r.lot_id}
              id={`${id}-opt-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => choose(r)}
            >
              {r.address}
            </li>
          ))}
        </ul>
      </form>
      <p className="visually-hidden" aria-live="polite">
        {liveMessage}
      </p>

      {status === "error" && (
        <div className="search-empty" role="alert">
          <h2>The address list did not load</h2>
          <p>Check your connection and try again. If it keeps happening, the service may be down for a moment.</p>
        </div>
      )}

      {notFound && (
        <div className="search-empty" role="status">
          <h2>No Portland address matches “{notFound}”</h2>
          <p>A few things that usually help:</p>
          <ul>
            <li>Type the house number and street name only, like “12 Pine St”.</li>
            <li>Leave out the unit number, city and ZIP code.</li>
            <li>Try the start of the street name, like “12 Pin”, and pick from the list.</li>
          </ul>
          <p>
            Lot Check only covers lots in the City of Portland, Maine. For other questions about a property, the City
            of Portland Permitting &amp; Inspections office can help.
          </p>
        </div>
      )}
    </div>
  );
}
