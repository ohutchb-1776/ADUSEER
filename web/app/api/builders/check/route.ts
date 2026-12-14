import { NextResponse, type NextRequest } from "next/server";
import { z } from "zod";
import { loadAddressIndex, loadLotReport } from "@/lib/data";
import { MAX_ADDRESSES, summarizeLot, type CheckRow } from "@/lib/lot-summary";
import { matchAddress } from "@/lib/search";

const BodySchema = z.object({
  addresses: z.array(z.string().max(300)).min(1).max(MAX_ADDRESSES),
});

/** POST /api/builders/check  { addresses: string[] }  -> { rows: CheckRow[] } in the order sent. */
export async function POST(req: NextRequest) {
  const text = await req.text();
  if (text.length > 20_000) return NextResponse.json({ error: "Request is too large." }, { status: 413 });
  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch {
    return NextResponse.json({ error: "Send the addresses as JSON." }, { status: 400 });
  }
  const parsed = BodySchema.safeParse(body);
  if (!parsed.success) {
    return NextResponse.json({ error: `Paste between 1 and ${MAX_ADDRESSES} addresses, one per line.` }, { status: 400 });
  }

  const index = await loadAddressIndex();
  const rows: CheckRow[] = await Promise.all(
    parsed.data.addresses.map(async (input): Promise<CheckRow> => {
      const entry = matchAddress(index, input);
      if (!entry) return { input, status: "unmatched" };
      const res = await loadLotReport(entry.lot_id);
      if (res.status !== "ok") return { input, status: "unreadable", lot_id: entry.lot_id, address: entry.address };
      return { input, status: "matched", summary: summarizeLot(res.report) };
    }),
  );
  return NextResponse.json({ rows });
}
