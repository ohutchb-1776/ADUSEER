/**
 * Browser-side access to engine output (NFR-4: address matching never leaves the browser).
 * The address index is fetched once without any query; lot reports are fetched by lot_id only.
 */
import { AddressIndexSchema, parseLotReport, type AddressIndexEntry, type LotReport } from "./lot-report";

let indexPromise: Promise<AddressIndexEntry[]> | null = null;

export function getAddressIndex(): Promise<AddressIndexEntry[]> {
  indexPromise ??= fetch("/api/address-index")
    .then(async (res) => {
      if (!res.ok) throw new Error(String(res.status));
      const data = (await res.json()) as { entries: unknown };
      return AddressIndexSchema.parse(data.entries);
    })
    .catch((e) => {
      indexPromise = null; // allow a retry
      throw e;
    });
  return indexPromise;
}

export async function getLotReport(lotId: string): Promise<LotReport | null> {
  const res = await fetch(`/data/lots/${encodeURIComponent(lotId)}.json`);
  if (!res.ok) return null;
  const parsed = parseLotReport(await res.json());
  return parsed.ok ? parsed.report : null;
}
