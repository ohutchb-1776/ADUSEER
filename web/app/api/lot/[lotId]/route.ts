import { NextResponse } from "next/server";
import { loadLotReport } from "@/lib/data";

/**
 * GET /api/lot/<lot_id> -> the full lot report (expanded from the packed shards), for client pages such as
 * the builder bulk check. Lot ids only, never address text (NFR-4).
 */
export async function GET(_req: Request, { params }: { params: Promise<{ lotId: string }> }) {
  const { lotId } = await params;
  const res = await loadLotReport(lotId);
  if (res.status === "not_found") return NextResponse.json({ error: "No report for that lot." }, { status: 404 });
  if (res.status === "invalid") {
    console.error("invalid lot report", lotId, res.issues.slice(0, 5));
    return NextResponse.json({ error: "That report could not be read." }, { status: 500 });
  }
  return NextResponse.json(res.report, { headers: { "Cache-Control": "public, s-maxage=86400, stale-while-revalidate=604800" } });
}
