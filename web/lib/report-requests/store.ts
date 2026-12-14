/**
 * Where report requests, builder-match requests and builder signups are saved (field `kind`).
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

/**
 * Sends each request as JSON to a webhook (Formspree, Google Apps Script, Zapier, etc.).
 * Use this on hosts with a read-only filesystem, such as Vercel.
 */
export class WebhookReportRequestStore implements ReportRequestStore {
  constructor(private readonly url: string) {}

  async save(record: ReportRequestRecord): Promise<void> {
    const res = await fetch(this.url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(record),
    });
    if (!res.ok) throw new Error(`Webhook responded ${res.status}`);
  }
}

/**
 * Choice of store:
 * 1. REPORT_REQUESTS_WEBHOOK_URL set -> webhook (recommended for hosted deployments).
 * 2. Running on Vercel without a webhook -> /tmp file. Vercel's /tmp is wiped between
 *    invocations, so requests are NOT kept: set the webhook before collecting real requests.
 * 3. Otherwise -> data/report-requests.jsonl in the project (local development).
 */
export function getStore(): ReportRequestStore {
  const webhook = process.env.REPORT_REQUESTS_WEBHOOK_URL;
  if (webhook) return new WebhookReportRequestStore(webhook);
  if (process.env.VERCEL) {
    console.warn("REPORT_REQUESTS_WEBHOOK_URL is not set; report requests are not being kept.");
    return new JsonlReportRequestStore("/tmp/report-requests.jsonl");
  }
  const file = process.env.REPORT_REQUESTS_FILE ?? path.join(process.cwd(), "data", "report-requests.jsonl");
  return new JsonlReportRequestStore(file);
}
