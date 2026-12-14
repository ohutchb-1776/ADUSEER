import { NextResponse, type NextRequest } from "next/server";
import { searchAddresses } from "@/lib/data";

export const dynamic = "force-dynamic";

/** GET /api/addresses?q=12 main -> up to 8 matching entries from address-index.json */
export async function GET(req: NextRequest) {
  const q = (req.nextUrl.searchParams.get("q") ?? "").slice(0, 200);
  try {
    return NextResponse.json({ results: await searchAddresses(q) });
  } catch (e) {
    console.error("address search failed", e);
    return NextResponse.json({ error: "The address list could not be loaded." }, { status: 503 });
  }
}
