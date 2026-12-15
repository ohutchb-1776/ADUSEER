"""Lot facts: everything the engine needs about one lot, read from the pipeline tables (schema lc).

Geometries are shapely objects in EPSG:26856 (US survey feet). Tests can build LotFacts by hand.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from shapely import wkb
from shapely.geometry.base import BaseGeometry

from .geometry import Edge


@dataclass
class Building:
    geom: BaseGeometry
    footprint_sqft: float


@dataclass
class OverlayHit:
    type: str  # historic_district | historic_landmark | flood | shoreland | resource_protection | coastal_flood_resilience
    name: str
    sqft: float
    geom: BaseGeometry | None = None  # overlay ∩ lot


@dataclass
class LotFacts:
    lot_id: str
    address: str | None
    geom: BaseGeometry
    area_sqft: float
    zone_code: str | None
    parcel_id: str | None = None
    zone_share: float = 1.0
    zones: list[dict] = field(default_factory=list)
    land_use: str | None = None
    living_units: float | None = None
    stories: float | None = None
    year_built: int | None = None
    assessor_sqft: float | None = None
    n_parts: int = 1
    frontage_ft: float = 0.0
    is_corner: bool = False
    is_through: bool = False
    front_streets: list[dict] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    buildings: list[Building] = field(default_factory=list)
    overlays: list[OverlayHit] = field(default_factory=list)
    depth_to_bedrock_in: float | None = None
    soils: list[dict] = field(default_factory=list)
    impervious_sqft: float = 0.0
    land_area: str | None = None
    is_island: bool = False
    in_pwd_sewer_area: bool | None = None
    in_pwd_water_area: bool | None = None
    owner_occupied_proxy: bool | None = None
    shoreline: BaseGeometry | None = None  # proxy for normal high-water line near the lot
    lon: float | None = None
    lat: float | None = None
    # v1.1: named street centerlines within 120 ft and neighbouring parcel boundaries (corner fallback)
    nearby_streets: list[tuple[str, BaseGeometry]] = field(default_factory=list)
    neighbor_lines: BaseGeometry | None = None
    corner_notes: list[str] = field(default_factory=list)

    @property
    def street_name(self) -> str | None:
        """Street part of the address ('46 BIRCHVALE DR' -> 'BIRCHVALE DR')."""
        if not self.address:
            return None
        m = re.match(r"^\s*[\d\-A-Z]*\d[\dA-Z\-]*\s+(.*)$", self.address.upper())
        return (m.group(1) if m else self.address.upper()).strip()

    def overlay(self, type_: str) -> list[OverlayHit]:
        return [o for o in self.overlays if o.type == type_]

    def overlay_sqft(self, type_: str) -> float:
        return sum(o.sqft for o in self.overlay(type_))


def normalize_parcel_id(pid: str) -> str:
    return " ".join(pid.split())


def _geom(b) -> BaseGeometry | None:
    return None if b is None else wkb.loads(bytes(b))


def load_lot(conn, lot_id: str) -> LotFacts | None:
    row = conn.execute(
        """SELECT f.lot_id, f.parcel_id, f.address, ST_AsBinary(p.geom), f.area_sqft, f.zone_code, f.zone_share, f.zones,
                  f.land_use, f.living_units, f.stories, f.year_built, f.assessor_sqft, f.n_parts, f.frontage_ft,
                  f.is_corner, f.is_through, f.front_streets, f.depth_to_bedrock_in, f.soils, f.impervious_sqft,
                  f.land_area, f.is_island, f.in_pwd_sewer_area, f.in_pwd_water_area, f.owner_occupied_proxy, f.lon, f.lat
           FROM lc.lot_facts f JOIN lc.parcels p USING (lot_id) WHERE f.lot_id = %s""", (lot_id,)).fetchone()
    if row is None:
        return None
    (lid, pid, address, g, area, zone, share, zones, land_use, units, stories, yb, asq, nparts, frontage, corner,
     through, fstreets, dtb, soils, imperv, land_area, island, sewer, water, ooc, lon, lat) = row
    lot = LotFacts(
        lot_id=lid, parcel_id=pid, address=address, geom=_geom(g), area_sqft=float(area), zone_code=zone,
        zone_share=float(share) if share is not None else 1.0, zones=_j(zones), land_use=land_use,
        living_units=_f(units), stories=_f(stories), year_built=yb, assessor_sqft=_f(asq), n_parts=nparts or 1,
        frontage_ft=float(frontage or 0), is_corner=bool(corner), is_through=bool(through), front_streets=_j(fstreets),
        depth_to_bedrock_in=_f(dtb), soils=_j(soils), impervious_sqft=float(imperv or 0), land_area=land_area,
        is_island=bool(island), in_pwd_sewer_area=sewer, in_pwd_water_area=water, owner_occupied_proxy=ooc,
        lon=lon, lat=lat)
    lot.edges = [Edge(geom=_geom(e), is_front=bool(f), street=s) for e, f, s in conn.execute(
        "SELECT ST_AsBinary(geom), is_front, street_name FROM lc.lot_edges WHERE lot_id = %s ORDER BY seq", (lid,))]
    lot.buildings = [Building(geom=_geom(b), footprint_sqft=float(a)) for b, a in conn.execute(
        "SELECT ST_AsBinary(geom), footprint_sqft FROM lc.lot_buildings WHERE lot_id = %s ORDER BY footprint_sqft DESC, building_id", (lid,))]
    # v1.1 corner fallback inputs: built, named centerlines near the lot + neighbouring parcel boundaries
    lot.nearby_streets = [(n, _geom(g)) for n, g in conn.execute(
        """SELECT s.name, ST_AsBinary(ST_Union(s.geom)) FROM lc.streets s, lc.parcels p
           WHERE p.lot_id = %s AND ST_DWithin(s.geom, p.geom, 120) AND coalesce(s.name, '') <> ''
             AND coalesce(s.not_built, '') = '' GROUP BY s.name ORDER BY s.name""", (lid,))]
    r = conn.execute(
        """SELECT ST_AsBinary(ST_Union(ST_Boundary(p2.geom))) FROM lc.parcels p, lc.parcels p2
           WHERE p.lot_id = %s AND p2.lot_id <> p.lot_id AND ST_DWithin(p2.geom, p.geom, 3)""", (lid,)).fetchone()
    lot.neighbor_lines = _geom(r[0]) if r and r[0] else None
    # overlay geometries clipped to the lot (for drawing and for subtraction)
    q = {
        "historic_district": "SELECT name, ST_AsBinary(ST_Union(ST_Intersection(h.geom, p.geom))) FROM lc.historic h, lc.parcels p WHERE p.lot_id=%s AND h.kind='district' AND ST_Intersects(h.geom,p.geom) GROUP BY name",
        "historic_landmark": "SELECT name, ST_AsBinary(ST_Union(ST_Intersection(h.geom, p.geom))) FROM lc.historic h, lc.parcels p WHERE p.lot_id=%s AND h.kind='landmark' AND ST_Intersects(h.geom,p.geom) GROUP BY name",
        "flood": "SELECT fld_zone, ST_AsBinary(ST_Union(ST_Intersection(f.geom, p.geom))) FROM lc.flood f, lc.parcels p WHERE p.lot_id=%s AND f.sfha AND ST_Intersects(f.geom,p.geom) GROUP BY fld_zone",
        "shoreland": "SELECT name, ST_AsBinary(ST_Union(ST_Intersection(s.geom, p.geom))) FROM lc.shoreland s, lc.parcels p WHERE p.lot_id=%s AND s.kind='shoreland' AND ST_Intersects(s.geom,p.geom) GROUP BY name",
        "resource_protection": "SELECT name, ST_AsBinary(ST_Union(ST_Intersection(s.geom, p.geom))) FROM lc.shoreland s, lc.parcels p WHERE p.lot_id=%s AND s.kind='resource_protection' AND ST_Intersects(s.geom,p.geom) GROUP BY name",
        "coastal_flood_resilience": "SELECT 'CFROZ', ST_AsBinary(ST_Union(ST_Intersection(c.geom, p.geom))) FROM lc.cfroz c, lc.parcels p WHERE p.lot_id=%s AND ST_Intersects(c.geom,p.geom)",
    }
    for t, sql in q.items():
        for name, gb in conn.execute(sql, (lid,)):
            g2 = _geom(gb)
            if g2 is not None and g2.area >= 1:
                lot.overlays.append(OverlayHit(type=t, name=name or t, sqft=round(g2.area, 1), geom=g2))
    if lot.overlay("shoreland") or lot.overlay("resource_protection"):
        # Shoreline PROXY (no high-water-line layer in data/raw): edges of SSURGO 'Water' map-unit
        # polygons plus island coastlines (city land-area polygons that are islands).
        r = conn.execute(
            """WITH p AS (SELECT geom FROM lc.parcels WHERE lot_id = %s),
               w AS (SELECT ST_Boundary(s.geom) AS g FROM lc.soil_polygons s, p
                     WHERE s.musym = 'W' AND ST_DWithin(s.geom, p.geom, 300)
                     UNION ALL
                     SELECT ST_Boundary(la.geom) FROM lc.land_areas la, p
                     WHERE la.is_island AND ST_DWithin(la.geom, p.geom, 300))
               SELECT ST_AsBinary(ST_Union(ST_Intersection(w.g, ST_Buffer(p.geom, 300)))) FROM w, p""", (lid,)).fetchone()
        lot.shoreline = _geom(r[0]) if r and r[0] else None
    return lot


def find_lot_id(conn, address: str | None = None, parcel_id: str | None = None) -> str | None:
    if parcel_id:
        r = conn.execute("SELECT lot_id FROM lc.lot_facts WHERE regexp_replace(parcel_id, '\\s+', ' ', 'g') = %s",
                         (normalize_parcel_id(parcel_id),)).fetchone()
        if r:
            return r[0]
    if address:
        a = address.upper().split(",")[0].strip()
        r = conn.execute("SELECT lot_id FROM lc.lot_facts WHERE upper(address) = %s ORDER BY area_sqft DESC LIMIT 1", (a,)).fetchone()
        if r:
            return r[0]
    return None


def _j(v):
    if v is None:
        return []
    return v if isinstance(v, (list, dict)) else json.loads(v)


def _f(v):
    return None if v is None else float(v)
