"""lotcheck.fetch: ArcGIS paging, SDA queries, retries/rate limiting, blocked hosts, manifest, CLI
behaviour. HTTP is mocked; no network needed."""

import hashlib
import io
import json
import urllib.error
import urllib.parse
from email.message import Message
from pathlib import Path

import pytest
import yaml

from lotcheck.fetch import arcgis, ssurgo
from lotcheck.fetch.http import FetchError, HostUnreachable, Http
from lotcheck.fetch.plan import ARCGIS_LAYERS, JOBS
from lotcheck.fetch.run import load_sources, run
from lotcheck.pipeline.config import RAW_LAYERS, RAW_TABLES

BOUNDARY_URL = "https://services1.arcgis.com/Z84SVYy1QoXoOXkk/arcgis/rest/services/Energov_Update_TestServer/FeatureServer/51"


class Resp(io.BytesIO):
    def __init__(self, body, headers=None):
        super().__init__(body if isinstance(body, bytes) else json.dumps(body).encode())
        self.headers = headers or {}


def http_error(url, code, headers=None):
    h = Message()
    for k, v in (headers or {}).items():
        h[k] = v
    return urllib.error.HTTPError(url, code, "err", h, io.BytesIO(b""))


class FakeArcGIS:
    """Minimal FeatureServer: layer info, returnCountOnly, and paged f=geojson queries."""

    def __init__(self, n=5, max_records=2, table=False, count=None):
        self.feats = [{"type": "Feature", "id": i + 1,
                       "geometry": None if table else {"type": "Point", "coordinates": [-70.25, 43.66 + i / 1000]},
                       "properties": {"OBJECTID": i + 1, "NAME": f"f{i}"}} for i in range(n)]
        self.max_records = max_records
        self.table = table
        self.count = n if count is None else count
        self.queries = []

    def __call__(self, req, timeout=None):
        u = urllib.parse.urlsplit(req.full_url)
        q = dict(urllib.parse.parse_qsl(u.query))
        if not u.path.endswith("/query"):
            return Resp({"name": "Test Layer", "type": "Table" if self.table else "Feature Layer",
                         "maxRecordCount": self.max_records, "objectIdField": "OBJECTID",
                         "extent": {"spatialReference": {"wkid": 26856, "latestWkid": 26856}},
                         "editingInfo": {"lastEditDate": 1}, "description": "", "copyrightText": "",
                         "fields": [{"name": "OBJECTID", "type": "esriFieldTypeOID", "alias": "OBJECTID", "x": 1}]})
        if q.get("returnCountOnly") == "true":
            return Resp({"count": self.count})
        self.queries.append(q)
        off, n = int(q["resultOffset"]), int(q["resultRecordCount"])
        page = self.feats[off:off + n]
        return Resp({"type": "FeatureCollection", "properties": {"exceededTransferLimit": off + n < len(self.feats)},
                     "features": page})


def fast_http(opener, **kw):
    sleeps = []
    h = Http(opener=opener, sleep=sleeps.append, **{"delay": 0, **kw})
    h.sleeps = sleeps
    return h


# ------------------------------------------------------------------ ArcGIS

def test_arcgis_pages_and_writes_geojson_and_meta(tmp_path):
    svc = FakeArcGIS(n=5, max_records=2)
    res = arcgis.fetch_layer(fast_http(svc), "https://example.org/FeatureServer/0", tmp_path, "src/layer.geojson")
    fc = json.loads((tmp_path / "src/layer.geojson").read_text())
    assert list(fc) == ["type", "features"]
    assert [f["id"] for f in fc["features"]] == [1, 2, 3, 4, 5]
    assert [q["resultOffset"] for q in svc.queries] == ["0", "2", "4"]
    assert all(q["outSR"] == "4326" and q["f"] == "geojson" and q["where"] == "1=1" for q in svc.queries)
    assert svc.queries[0]["orderByFields"] == "OBJECTID ASC"
    meta = json.loads((tmp_path / "src/layer.meta.json").read_text())
    assert meta["feature_count"] == meta["server_count"] == 5
    assert meta["output_crs"] == "EPSG:4326" and meta["native_wkid"]["wkid"] == 26856
    assert meta["fields"] == [{"name": "OBJECTID", "type": "esriFieldTypeOID", "alias": "OBJECTID"}]
    assert res[0].feature_count == 5


def test_arcgis_table_has_no_outsr(tmp_path):
    svc = FakeArcGIS(n=3, max_records=10, table=True)
    arcgis.fetch_layer(fast_http(svc), "https://example.org/FeatureServer/0", tmp_path, "t.geojson")
    assert "outSR" not in svc.queries[0]
    assert json.loads((tmp_path / "t.meta.json").read_text())["output_crs"] is None


def test_arcgis_count_mismatch_fails_and_writes_nothing(tmp_path):
    svc = FakeArcGIS(n=3, count=4)
    with pytest.raises(FetchError, match="server reports 4"):
        arcgis.fetch_layer(fast_http(svc), "https://example.org/FeatureServer/0", tmp_path, "x.geojson")
    assert not (tmp_path / "x.geojson").exists()


def test_arcgis_error_body_is_retried():
    calls = []

    def opener(req, timeout=None):
        calls.append(1)
        return Resp({"error": {"code": 504, "message": "timeout"}} if len(calls) == 1 else {"count": 7})

    h = fast_http(opener)
    assert arcgis.server_count(h, "https://example.org/FeatureServer/0") == 7
    assert len(calls) == 2


# ------------------------------------------------------------------ HTTP client

def test_retries_on_5xx_with_backoff_then_succeeds():
    calls = []

    def opener(req, timeout=None):
        calls.append(req.full_url)
        if len(calls) < 3:
            raise http_error(req.full_url, 503)
        return Resp(b"ok")

    h = fast_http(opener, backoff=2.0)
    assert h.request("https://example.org/a") == b"ok"
    assert len(calls) == 3 and h.sleeps == [2.0, 4.0]


def test_retry_after_header_is_respected():
    calls = []

    def opener(req, timeout=None):
        calls.append(1)
        if len(calls) == 1:
            raise http_error(req.full_url, 429, {"Retry-After": "7"})
        return Resp(b"ok")

    h = fast_http(opener)
    h.request("https://example.org/a")
    assert h.sleeps == [7.0]


def test_4xx_is_not_retried():
    calls = []

    def opener(req, timeout=None):
        calls.append(1)
        raise http_error(req.full_url, 404)

    with pytest.raises(FetchError, match="HTTP 404"):
        fast_http(opener).request("https://example.org/a")
    assert len(calls) == 1


def test_proxy_denial_is_host_unreachable_without_retry():
    calls = []

    def opener(req, timeout=None):
        calls.append(1)
        raise urllib.error.URLError(OSError("Tunnel connection failed: 403 Forbidden"))

    with pytest.raises(HostUnreachable) as ei:
        fast_http(opener).request("https://hazards.fema.gov/x")
    assert len(calls) == 1
    assert ei.value.host == "hazards.fema.gov" and "blocked or unreachable" in str(ei.value)


def test_connection_reset_retried_then_host_unreachable():
    calls = []

    def opener(req, timeout=None):
        calls.append(1)
        raise urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))

    with pytest.raises(HostUnreachable, match="download.geofabrik.de"):
        fast_http(opener, retries=3).request("https://download.geofabrik.de/x")
    assert len(calls) == 3


def test_rate_limit_waits_between_requests_to_same_host():
    t = [100.0]
    sleeps = []
    h = Http(delay=1.0, opener=lambda req, timeout=None: Resp(b"x"), sleep=sleeps.append, clock=lambda: t[0])
    h.request("https://a.example/1")
    t[0] += 0.25
    h.request("https://a.example/2")
    h.request("https://b.example/1")  # other host: no wait
    assert sleeps == [pytest.approx(0.75)]


# ------------------------------------------------------------------ SSURGO

def test_ssurgo_queries_and_outputs(tmp_path):
    seen = []

    def opener(req, timeout=None):
        sql = json.loads(req.data)["query"]
        seen.append(sql)
        if "FROM mupolygon" in sql:
            return Resp({"Table": [["mukey", "musym", "areasymbol", "wkt"],
                                   ["2", "B", "ME005", "POLYGON ((0 0, 1 0, 1 1, 0 0))"],
                                   ["10", "A", "ME005", "POLYGON ((0 0, 2 0, 2 2, 0 0))"]]})
        return Resp({"Table": [["mukey", "brockdepmin"], ["10", None]]})

    res = ssurgo.fetch_ssurgo(fast_http(opener), tmp_path)
    assert "IN ('10','2')" in seen[1]  # string-sorted, like the original queries
    fc = json.loads((tmp_path / ssurgo.POLYGON_FILE).read_text())
    assert fc["features"][0]["properties"] == {"mukey": "2", "musym": "B", "areasymbol": "ME005"}
    assert fc["features"][0]["geometry"]["type"] == "Polygon"
    assert json.loads((tmp_path / "usda_ssurgo/ssurgo_muaggatt.json").read_text()) == [{"mukey": "10", "brockdepmin": None}]
    meta = json.loads((tmp_path / ssurgo.META_FILE).read_text())
    assert meta["polygons"] == 2 and meta["mukeys"] == 2 and set(meta["queries"]) >= set(ssurgo.TABLE_SQL)
    assert {r.path for r in res} == set(ssurgo.OUTPUTS)


# ------------------------------------------------------------------ plan vs sources.yaml and pipeline

def test_every_source_local_path_and_pipeline_input_is_fetched():
    outputs = {o for j in JOBS for o in j.outputs}
    for s in load_sources():
        if s.get("local_path"):
            assert s["local_path"].removeprefix("data/raw/") in outputs, s["id"]
    for layer in RAW_LAYERS:
        assert layer.path in outputs, layer.path
    for rel in RAW_TABLES.values():
        assert rel in outputs, rel


def test_plan_source_ids_exist_in_yaml_and_outputs_unique():
    ids = {s["id"] for s in load_sources()}
    assert {j.source_id for j in JOBS} <= ids
    outputs = [o for j in JOBS for o in j.outputs]
    assert len(outputs) == len(set(outputs))
    assert all(url.startswith("https://") for _, _, url in ARCGIS_LAYERS)


# ------------------------------------------------------------------ runner + manifest

@pytest.fixture()
def sources_yaml(tmp_path):
    p = tmp_path / "sources.yaml"
    p.write_text(yaml.safe_dump({"sources": [
        {"id": "portland_boundary", "status": "downloaded", "local_path": "data/raw/portland_boundary/city_boundary.geojson"},
        {"id": "fema_nfhl", "status": "blocked", "local_path": None, "notes": "connection reset"},
    ]}))
    return p


def test_run_downloads_writes_manifest_and_skips_existing(tmp_path, sources_yaml):
    dest = tmp_path / "raw"
    svc = FakeArcGIS(n=3, max_records=2)
    logs = []
    assert run(dest=dest, http=fast_http(svc), sources_path=sources_yaml, log=logs.append) == 0
    out = dest / "portland_boundary/city_boundary.geojson"
    m = json.loads((dest / "manifest.json").read_text())["files"]["portland_boundary/city_boundary.geojson"]
    assert m["source_id"] == "portland_boundary" and m["url"] == BOUNDARY_URL and m["feature_count"] == 3
    assert m["sha256"] == hashlib.sha256(out.read_bytes()).hexdigest() and m["status"] == "downloaded"
    assert m["fetched_at"]
    assert any("fema_nfhl: not fetched" in line and "connection reset" in line for line in logs)

    # second run: file present -> no HTTP, status "present"
    svc2 = FakeArcGIS(n=4)
    logs.clear()
    assert run(dest=dest, http=fast_http(svc2), sources_path=sources_yaml, log=logs.append) == 0
    assert svc2.queries == [] and any("already present" in line for line in logs)
    assert len(json.loads(out.read_text())["features"]) == 3

    # --force re-downloads
    assert run(dest=dest, force=True, http=fast_http(svc2), sources_path=sources_yaml, log=logs.append) == 0
    assert len(json.loads(out.read_text())["features"]) == 4


def test_run_existing_file_without_manifest_gets_entry_from_meta(tmp_path, sources_yaml):
    dest = tmp_path / "raw"
    (dest / "portland_boundary").mkdir(parents=True)
    (dest / "portland_boundary/city_boundary.geojson").write_text('{"type": "FeatureCollection", "features": [{}, {}]}')
    (dest / "portland_boundary/city_boundary.meta.json").write_text(
        json.dumps({"source_url": BOUNDARY_URL, "downloaded_at": "2026-12-14T15:24:39+00:00", "feature_count": 2}))
    assert run(dest=dest, http=fast_http(FakeArcGIS()), sources_path=sources_yaml, log=lambda s: None) == 0
    m = json.loads((dest / "manifest.json").read_text())["files"]["portland_boundary/city_boundary.geojson"]
    assert m["fetched_at"] == "2026-12-14T15:24:39+00:00" and m["feature_count"] == 2 and m["status"] == "present"


def test_run_reports_blocked_host_and_fails(tmp_path, sources_yaml):
    def opener(req, timeout=None):
        raise urllib.error.URLError(OSError("Tunnel connection failed: 403 Forbidden"))

    logs = []
    rc = run(dest=tmp_path / "raw", http=fast_http(opener), sources_path=sources_yaml, log=logs.append)
    assert rc == 1
    text = "\n".join(logs)
    assert "services1.arcgis.com is blocked or unreachable" in text and "Blocked/unreachable hosts" in text
    assert not (tmp_path / "raw/portland_boundary/city_boundary.geojson").exists()


def test_run_only_unknown_id(tmp_path, sources_yaml):
    logs = []
    assert run(only=["nope"], dest=tmp_path, http=fast_http(FakeArcGIS()), sources_path=sources_yaml,
               log=logs.append) == 2
    assert "unknown source id" in logs[0]


def test_run_only_filters(tmp_path, sources_yaml):
    svc = FakeArcGIS()
    assert run(only=["fema_nfhl"], dest=tmp_path, http=fast_http(svc), sources_path=sources_yaml,
               log=lambda s: None) == 0
    assert svc.queries == [] and not (tmp_path / "portland_boundary").exists()
