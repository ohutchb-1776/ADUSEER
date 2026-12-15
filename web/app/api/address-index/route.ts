import { NextResponse } from "next/server";
import { loadAddressIndex } from "@/lib/data";

export const dynamic = "force-dynamic";

/**
 * GET /api/address-index -> the whole address index (engine lots, plus FIXTURE lots when showFixtures()).
 * NFR-4 / AC-26 / AC-46 (audit 2026-12-15): the browser downloads the index once and matches addresses locally,
 * so no typed or pasted address text is ever sent to the server. This route takes no query.
 */
export async function GET() {
  try {
    return NextResponse.json(
      { entries: await loadAddressIndex() },
      { headers: { "Cache-Control": "public, s-maxage=3600, stale-while-revalidate=86400" } },
    );
  } catch (e) {
    console.error("address index failed", e);
    return NextResponse.json({ error: "The address list could not be loaded." }, { status: 503 });
  }
}
