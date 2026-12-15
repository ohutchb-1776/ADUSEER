import type { AddressIndexEntry } from "./lot-report";

const ABBREVIATIONS: Record<string, string> = {
  street: "st", avenue: "ave", road: "rd", lane: "ln", drive: "dr", court: "ct",
  place: "pl", terrace: "ter", boulevard: "blvd", square: "sq", circle: "cir",
  north: "n", south: "s", east: "e", west: "w",
};

/** Lowercase, drop punctuation, and shorten common street words so "Example Street" finds "Example St". */
export function normalizeAddress(s: string): string[] {
  return s
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter(Boolean)
    .map((t) => ABBREVIATIONS[t] ?? t);
}

/** Every query word must start a word of the address. Addresses that start with the query rank first. */
export function searchIndex(entries: AddressIndexEntry[], query: string, limit = 8): AddressIndexEntry[] {
  const q = normalizeAddress(query);
  if (q.length === 0) return [];
  const scored: { e: AddressIndexEntry; score: number }[] = [];
  for (const e of entries) {
    const words = normalizeAddress(e.address);
    if (!q.every((t) => words.some((w) => w.startsWith(t)))) continue;
    const startsWith = words.join(" ").startsWith(q.join(" "));
    scored.push({ e, score: (startsWith ? 0 : 1) * 1000 + words.length });
  }
  return scored
    .sort((a, b) => a.score - b.score || a.e.address.localeCompare(b.e.address))
    .slice(0, limit)
    .map((s) => s.e);
}

/**
 * Match one pasted address line to a single index entry, for bulk checks.
 * Drops anything after the first comma ("12 Main St, Portland, ME 04101" -> "12 Main St") and a
 * trailing unit ("Apt 2", "#3"),
 * then takes an exact normalized match, or the only entry the prefix search finds.
 * Returns null when nothing or more than one address matches, so a wrong lot is never guessed.
 */
export function matchAddress(entries: AddressIndexEntry[], line: string): AddressIndexEntry | null {
  const street = line
    .split(",")[0]
    .replace(/\s+(apt|apartment|unit|ste|suite|fl|floor)\.?\s*\S+$/i, "")
    .replace(/\s+#\s*\S+$/, "")
    .trim();
  const key = normalizeAddress(street).join(" ");
  if (!key) return null;
  const exact = entries.find((e) => normalizeAddress(e.address).join(" ") === key);
  if (exact) return exact;
  const hits = searchIndex(entries, street, 2);
  return hits.length === 1 ? hits[0] : null;
}
