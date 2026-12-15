import { randomUUID } from "node:crypto";
import { NextResponse, type NextRequest } from "next/server";
import { ReportRequestInputSchema, builderContact, type ReportRequestRecord } from "@/lib/report-requests/schema";
import { getStore } from "@/lib/report-requests/store";

const MAX_BODY_BYTES = 4_000;

/**
 * POST /api/report-requests
 *   { kind?: "report_request" | "builder_match", lot_id, address, email, phone?, timeline? }
 *   { kind: "builder_signup", name, company, builder_type?, email, phone? }
 * A missing kind means "report_request" (v1 clients).
 */
export async function POST(req: NextRequest) {
  const text = await req.text();
  if (text.length > MAX_BODY_BYTES) {
    return NextResponse.json({ error: "Request is too large." }, { status: 413 });
  }
  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch {
    return NextResponse.json({ error: "Send the form as JSON." }, { status: 400 });
  }

  const parsed = ReportRequestInputSchema.safeParse(body);
  if (!parsed.success) {
    const fieldErrors: Record<string, string> = {};
    for (const issue of parsed.error.issues) {
      // Unknown kind -> a form-level error rather than a field error.
      const key = issue.path[0] === "kind" ? "form" : String(issue.path[0] ?? "form");
      fieldErrors[key] ??= issue.message;
    }
    return NextResponse.json({ error: "Some fields need attention.", fieldErrors }, { status: 400 });
  }

  const { website, ...data } = parsed.data;
  const id = randomUUID();
  // Honeypot filled in: answer as if it worked, but keep nothing.
  if (website) return NextResponse.json({ ok: true, id }, { status: 201 });

  try {
    // FR-X5 / AC-48: lot requests carry builder_contact; without the ticked box it is "no builder contact".
    const meta = { id, created_at: new Date().toISOString() };
    const record: ReportRequestRecord =
      "lot_id" in data ? { ...data, ...meta, builder_contact: builderContact(data.builder_consent) } : { ...data, ...meta };
    await getStore().save(record);
  } catch (e) {
    console.error("report request save failed", e);
    return NextResponse.json({ error: "Your request was not saved. Try again in a minute." }, { status: 500 });
  }
  return NextResponse.json({ ok: true, id }, { status: 201 });
}
