/**
 * Where "Get the full report" requests are saved.
 *
 * Today: one JSON object per line in data/report-requests.jsonl (gitignored).
 * To move to a database, write another ReportRequestStore and return it from getStore().
 */
import "server-only";
import { appendFile, mkdir } from "node:fs/promises";
import path from "node:path";
import type { ReportRequestRecord } from "./schema";

export interface ReportRequestStore {
  save(record: ReportRequestRecord): Promise<void>;
}

export class JsonlReportRequestStore implements ReportRequestStore {
  constructor(private readonly file: string) {}

  async save(record: ReportRequestRecord): Promise<void> {
    await mkdir(path.dirname(this.file), { recursive: true });
    // A single appendFile call per record keeps lines whole for this low volume.
    await appendFile(this.file, JSON.stringify(record) + "\n", "utf8");
  }
}

export function getStore(): ReportRequestStore {
  const file = process.env.REPORT_REQUESTS_FILE ?? path.join(process.cwd(), "data", "report-requests.jsonl");
  return new JsonlReportRequestStore(file);
}
