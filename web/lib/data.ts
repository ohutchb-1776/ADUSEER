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
import { readPackedReport } from "./packed";

// turbopackIgnore: these reads are dynamic, so without the hint Next traces the whole project into the server
// bundle. The files the server needs (lot JSON, address indexes, plan PDFs for the existence check) are added
// explicitly with `outputFileTracingIncludes` in next.config.ts, which keeps a Vercel function small.
const DATA_DIR = process.env.LOT_DATA_DIR ?? path.join(/*turbopackIgnore: true*/ process.cwd(), "public", "data");
const dataPath = (...parts: string[]) => path.join(/*turbopackIgnore: true*/ DATA_DIR, ...parts);

/**
 * FIXTURE (sample) lots are shown in development, and in production only when SHOW_FIXTURES=1.
 * HIDE_FIXTURES=1 still hides them everywhere (older setting).
 */
export function showFixtures(): boolean {
  if (process.env.HIDE_FIXTURES === "1") return false;
  if (process.env.SHOW_FIXTURES === "1") return true;
  return process.env.NODE_ENV !== "production";
}
const LOT_ID_RE = /^[A-Za-z0-9_.-]{1,128}$/;

export type LotLoad =
  | { status: "ok"; report: LotReport }
  | { status: "not_found" }
  | { status: "invalid"; issues: string[] };

export async function loadLotReport(lotId: string): Promise<LotLoad> {
  if (!LOT_ID_RE.test(lotId) || lotId.includes("..")) return { status: "not_found" };
  // Every real lot is in the packed shards (lib/packed.ts); public/data/lots/ only holds sample fixtures.
  let json: unknown = null;
  try {
    json = await readPackedReport(lotId);
  } catch (e) {
    return { status: "invalid", issues: [`Packed data could not be read: ${(e as Error).message}`] };
  }
  if (json === null) {
    let raw: string;
    try {
      raw = await readFile(dataPath("lots", `${lotId}.json`), "utf8");
    } catch {
      return { status: "not_found" };
    }
    try {
      json = JSON.parse(raw);
    } catch (e) {
      return { status: "invalid", issues: [`File is not valid JSON: ${(e as Error).message}`] };
    }
  }
  const parsed = parseLotReport(json);
  if (parsed.ok && parsed.report.fixture && !showFixtures()) return { status: "not_found" };
  return parsed.ok ? { status: "ok", report: parsed.report } : { status: "invalid", issues: parsed.issues };
}

// The address index can be large; cache it in memory and reload when the file changes.
const cache = new Map<string, { mtimeMs: number; entries: AddressIndexEntry[] }>();

async function readIndex(name: string, optional: boolean): Promise<AddressIndexEntry[]> {
  const file = dataPath(name);
  let mtimeMs: number;
  try {
    ({ mtimeMs } = await stat(file));
  } catch (e) {
    if (optional) return [];
    throw e;
  }
  const hit = cache.get(file);
  if (hit && hit.mtimeMs === mtimeMs) return hit.entries;
  const entries = AddressIndexSchema.parse(JSON.parse(await readFile(file, "utf8")));
  cache.set(file, { mtimeMs, entries });
  return entries;
}

/**
 * address-index.json is the engine's file. The three sample lots live in
 * fixture-address-index.json (written by `npm run fixtures`) and are added only when showFixtures().
 */
export async function loadAddressIndex(): Promise<AddressIndexEntry[]> {
  const real = await readIndex("address-index.json", false);
  if (!showFixtures()) return real;
  const fixtures = await readIndex("fixture-address-index.json", true);
  const seen = new Set(real.map((e) => e.lot_id));
  return [...real, ...fixtures.filter((e) => !seen.has(e.lot_id))];
}

/** Whether a public/data file exists (used for optional site plan PDFs). */
export async function publicDataFileExists(publicPath: string): Promise<boolean> {
  // publicPath looks like "/data/plans/<lot_id>.pdf"; only allow files under DATA_DIR.
  if (!publicPath.startsWith("/data/") || publicPath.includes("..")) return false;
  try {
    return (await stat(dataPath(publicPath.slice("/data/".length)))).isFile();
  } catch {
    return false;
  }
}
