/**
 * Server-only reader for packed lot reports (web/lot-data, written by `python -m lotcheck.export.pack`).
 *
 * Layout: dict.json.gz holds strings/objects shared by many reports; shards/<map-block>.json.gz holds
 * {lot_id: report} where shared values are replaced by {"$d": index}. expandPacked() restores them.
 */
import "server-only";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { gunzipSync } from "node:zlib";

const PACK_DIR = process.env.LOT_PACK_DIR ?? path.join(/*turbopackIgnore: true*/ process.cwd(), "lot-data");

/** Same rule as shard_key() in src/lotcheck/export/pack.py. */
export function shardKey(lotId: string): string {
  const m = /^([0-9A-Za-z]+-[A-Za-z]*)/.exec(lotId);
  const key = m ? m[1] : lotId.slice(0, 3);
  return key.replace(/[^0-9A-Za-z-]/g, "_");
}

/** Replace {"$d": i} with values[i], recursively. Values are already fully expanded. */
export function expandPacked(o: unknown, values: readonly unknown[]): unknown {
  if (Array.isArray(o)) return o.map((v) => expandPacked(v, values));
  if (o && typeof o === "object") {
    const rec = o as Record<string, unknown>;
    const keys = Object.keys(rec);
    if (keys.length === 1 && keys[0] === "$d" && typeof rec.$d === "number") {
      // Copy so a caller mutating one report can't change the shared dictionary.
      return structuredClone(values[rec.$d]);
    }
    const out: Record<string, unknown> = {};
    for (const k of keys) out[k] = expandPacked(rec[k], values);
    return out;
  }
  return o;
}

async function readGz(file: string): Promise<unknown> {
  return JSON.parse(gunzipSync(await readFile(path.join(/*turbopackIgnore: true*/ PACK_DIR, file))).toString("utf8"));
}

let dictPromise: Promise<unknown[]> | null = null;
function dictionary(): Promise<unknown[]> {
  dictPromise ??= readGz("dict.json.gz")
    .then((d) => (d as { values: unknown[] }).values)
    .catch((e) => {
      dictPromise = null;
      throw e;
    });
  return dictPromise;
}

// Small LRU of decoded shards (each is a few hundred KB once parsed).
const SHARD_CACHE_SIZE = 64;
const shards = new Map<string, Record<string, unknown>>();

async function shard(key: string): Promise<Record<string, unknown> | null> {
  const hit = shards.get(key);
  if (hit) {
    shards.delete(key);
    shards.set(key, hit);
    return hit;
  }
  let data: Record<string, unknown>;
  try {
    data = (await readGz(path.join("shards", `${key}.json.gz`))) as Record<string, unknown>;
  } catch {
    return null;
  }
  shards.set(key, data);
  if (shards.size > SHARD_CACHE_SIZE) shards.delete(shards.keys().next().value as string);
  return data;
}

/** The expanded (still unvalidated) report for lotId, or null when no packed report exists. */
export async function readPackedReport(lotId: string): Promise<unknown | null> {
  const s = await shard(shardKey(lotId));
  if (!s || !Object.prototype.hasOwnProperty.call(s, lotId)) return null;
  return expandPacked(s[lotId], await dictionary());
}
