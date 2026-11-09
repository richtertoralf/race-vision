#!/usr/bin/env python3
"""Store unmodified Race Vision API v1 responses (GET only) with request metadata.

Each response body is written byte-for-byte as returned (<n>-<name>.json), plus
<n>-<name>.meta.json with URL, parameters, HTTP status, headers, request start/end
(UTC), body size and SHA-256. Nothing is parsed or rewritten before saving.
Usage: python3 -I snapshot_api.py <base_url> <out_dir>
"""
import hashlib, json, os, sys, urllib.error, urllib.request
from datetime import datetime, timezone
from urllib.parse import urlencode

BASE, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
os.makedirs(OUT, exist_ok=True)
n = 0
index = []

def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

def get(name, path, params=None, note=""):
    global n
    n += 1
    url = BASE + path + ("?" + urlencode(params) if params else "")
    start = now()
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            status, headers, body = r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        status, headers, body = e.code, dict(e.headers), e.read()
    end = now()
    stem = f"{n:03d}-{name}"
    with open(os.path.join(OUT, stem + ".json"), "wb") as f:
        f.write(body)
    meta = {"file": stem + ".json", "method": "GET", "url": url, "path": path, "params": params or {},
            "note": note, "http_status": status, "headers": headers, "requested_at": start, "received_at": end,
            "size_bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    with open(os.path.join(OUT, stem + ".meta.json"), "w") as f:
        json.dump(meta, f, indent=1, ensure_ascii=False)
    index.append(meta)
    try:
        return json.loads(body)
    except ValueError:
        return None

status = get("status", "/api/v1/status")
get("sources", "/api/v1/sources")
runs = get("runs", "/api/v1/runs")
get("tracks-all", "/api/v1/tracks", {"state": "all"})
get("bibs-plausible", "/api/v1/bibs", {"bib": "plausible", "state": "all"})
get("bibs-read", "/api/v1/bibs", {"bib": "read", "state": "all"})

# Events: all pages from the oldest retained event, limit at the documented maximum.
page, cursor = 0, None
while True:
    page += 1
    params = {"limit": 10000}
    if cursor:
        params["since"] = cursor
    ev = get(f"events-page{page:03d}", "/api/v1/events", params, "full pagination from oldest retained event")
    if not ev or not ev.get("more"):
        break
    cursor = ev["next"]

get("telemetry-3600", "/api/v1/telemetry", {"seconds": 3600}, "maximum window")

# Runs and tracks the run files know about: ask the API explicitly (expected to answer 404 / empty if not retained).
for run_id in ["20261024T130736-b2b863", "20261025T083027-38df8f", "20261107T142936-b6ce61",
               "c855fe15bd1845f08ceca239729d2509", "ba2ae306b1834eddbcd6276f2ca85390"]:
    get(f"tracks-run-{run_id[:15]}", "/api/v1/tracks", {"state": "all", "run_id": run_id})
    get(f"bibs-read-run-{run_id[:15]}", "/api/v1/bibs", {"bib": "read", "state": "all", "run_id": run_id})

# Time machine: one media_time inside each Mittweida run (values from the run files, see report).
for run_id, mt in [("20261107T142936-b6ce61", 600.0), ("c855fe15bd1845f08ceca239729d2509", 1400.0),
                   ("ba2ae306b1834eddbcd6276f2ca85390", 5000.0)]:
    get(f"lookup-{run_id[:15]}", "/api/v1/lookup", {"media_time": mt, "run_id": run_id})
get("lookup-current", "/api/v1/lookup", {"media_time": 5000.0}, "without run_id = current run")

# A track detail of the main Mittweida run (track id taken from run files: first bib_plausible track).
for tid in sys.argv[3:]:
    get(f"track-{tid}", f"/api/v1/tracks/{tid}", {"run_id": "ba2ae306b1834eddbcd6276f2ca85390"})

# Operator view (includes test runs; not a consumer interface, documented separately).
get("observe-runs", "/api/v1/capture/observe/runs", None, "operator view incl. test runs")
get("observe-events-page001", "/api/v1/capture/observe/events", {"limit": 10000}, "operator view incl. test runs, first page")

get("status-end", "/api/v1/status", None, "second status call to bracket the snapshot")
with open(os.path.join(OUT, "INDEX.json"), "w") as f:
    json.dump({"base_url": BASE, "files": index}, f, indent=1, ensure_ascii=False)
print(n, "requests")
