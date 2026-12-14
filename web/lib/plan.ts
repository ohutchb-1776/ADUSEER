/**
 * Turns a lot report into plain drawing data shared by the 2D map and the 3D view.
 * Runs on the server; the result is serialisable and passed to client components.
 */
import {
  dominantAngle,
  geometryCenter,
  makeProjection,
  placeAdu,
  projectGeometry,
  type Poly,
  type Ring,
  type XY,
} from "./geometry";
import type { AreaGeometry, LotReport } from "./lot-report";

/** Building heights are not in the contract; the 3D view uses this and says so. */
export const ASSUMED_BUILDING_HEIGHT_FT = 24;
/** A one-and-a-half storey cottage; never taller than the zone's limit. */
export const TYPICAL_ADU_HEIGHT_FT = 20;

export interface PlanData {
  /** GeoJSON (lon/lat) for the map. */
  lotGeo: AreaGeometry;
  buildingsGeo: AreaGeometry[];
  buildableGeo: AreaGeometry | null;
  aduGeo: AreaGeometry | null;
  center: XY;
  /** Local feet for the 3D view. */
  lotLocal: Poly[];
  buildingsLocal: Poly[][];
  buildableLocal: Poly[] | null;
  aduLocal: Ring | null;
  aduHeightFt: number | null;
  aduSqft: number | null;
  aduReduced: boolean;
  /** Why no ADU is drawn, in plain words. Null when one is drawn. */
  aduMissingReason: string | null;
}

export function buildPlan(report: LotReport): PlanData {
  const where = report.answers.where;
  const center = geometryCenter(report.lot.geometry);
  const proj = makeProjection(center);
  const lotLocal = projectGeometry(report.lot.geometry, proj);
  const buildingsLocal = report.existing_buildings.map((b) => projectGeometry(b.geometry, proj));
  const buildableLocal = where.buildable_area ? projectGeometry(where.buildable_area, proj) : null;

  let aduLocal: Ring | null = null;
  let aduSqft: number | null = null;
  let aduReduced = false;
  let aduMissingReason: string | null = null;

  if (!buildableLocal) {
    aduMissingReason = "No buildable area was found on this lot, so no ADU is drawn.";
  } else if (!where.max_adu_footprint_sqft) {
    aduMissingReason = "The largest allowed ADU footprint is not known yet, so no ADU is drawn.";
  } else {
    const placed = placeAdu(buildableLocal, where.max_adu_footprint_sqft, dominantAngle(lotLocal[0][0]));
    if (placed) {
      aduLocal = placed.corners;
      aduSqft = Math.round(placed.areaSqft);
      aduReduced = placed.reduced;
    } else {
      aduMissingReason = "The buildable area is too narrow to draw a practical ADU footprint.";
    }
  }

  const aduHeightFt = aduLocal
    ? Math.min(TYPICAL_ADU_HEIGHT_FT, where.max_height_ft ?? TYPICAL_ADU_HEIGHT_FT)
    : null;

  return {
    lotGeo: report.lot.geometry,
    buildingsGeo: report.existing_buildings.map((b) => b.geometry),
    buildableGeo: where.buildable_area,
    aduGeo: aduLocal
      ? { type: "Polygon", coordinates: [[...aduLocal, aduLocal[0]].map((p) => proj.toLonLat(p))] }
      : null,
    center,
    lotLocal,
    buildingsLocal,
    buildableLocal,
    aduLocal,
    aduHeightFt,
    aduSqft,
    aduReduced,
    aduMissingReason,
  };
}
