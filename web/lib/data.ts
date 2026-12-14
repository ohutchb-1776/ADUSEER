/**
 * Server-only access to engine output in public/data/ (see CONTRACT.md).
 *
 * Files are read from disk at request time rather than bundled, so the engine can
 * overwrite them without a rebuild. Set LOT_DATA_DIR to read from somewhere else.
 */
import "server-only";
import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import { AddressIndexSchema, parseLotReport, type AddressIndexEntry, type LotReport } from "./lot-report";
import { searchIndex } from "./search";

const DATA_DIR = process.env.LOT_DATA_DIR ?? path.join(process.cwd(), "public", "data");
const LOT_ID_RE = /^[A-Za-z0-9_.-]{1,128}$/;

export type LotLoad =
  | { status: "ok"; report: LotReport }
  | { status: "not_found" }
  | { status: "invalid"; issues: string[] };

export async function loadLotReport(lotId: string): Promise<LotLoad> {
  if (!LOT_ID_RE.test(lotId) || lotId.includes("..")) return { status: "not_found" };
  let raw: string;
  try {
    raw = await readFile(path.join(DATA_DIR, "lots", `${lotId}.json`), "utf8");
  } catch {
    return { status: "not_found" };
  }
  let json: unknown;
  try {
    json = JSON.parse(raw);
  } catch (e) {
    return { status: "invalid", issues: [`File is not valid JSON: ${(e as Error).message}`] };
  }
  const parsed = parseLotReport(json);
  return parsed.ok ? { status: "ok", report: parsed.report } : { status: "invalid", issues: parsed.issues };
}

// The address index can be large; cache it in memory and reload when the file changes.
let cache: { mtimeMs: number; entries: AddressIndexEntry[] } | null = null;

export async function loadAddressIndex(): Promise<AddressIndexEntry[]> {
  const file = path.join(DATA_DIR, "address-index.json");
  const { mtimeMs } = await stat(file);
  if (cache && cache.mtimeMs === mtimeMs) return cache.entries;
  const entries = AddressIndexSchema.parse(JSON.parse(await readFile(file, "utf8")));
  cache = { mtimeMs, entries };
  return entries;
}

export async function searchAddresses(query: string, limit = 8): Promise<AddressIndexEntry[]> {
  return searchIndex(await loadAddressIndex(), query, limit);
}
