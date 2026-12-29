"""Request a public OSM snapshot. Save approved map attributes only."""
import argparse
import gzip
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

RELATION = 2022291
ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)
QUERY = f"""[out:json][timeout:120];
rel({RELATION})->.district;
.district out geom;
.district map_to_area->.study;
(
  node["place"~"^(city|town|village|hamlet)$"]["name"](area.study);
  nwr["amenity"="school"](area.study);
);
out center;
way["highway"~"^(trunk|primary|secondary|motorway)$"](area.study);
out geom;"""


def coords(points):
    return [[round(p["lon"], 6), round(p["lat"], 6)] for p in points if p]


def project(raw):
    if raw.get("remark"):
        raise ValueError(raw["remark"][:200])
    features = {"boundary": [], "places": [], "schools": [], "roads": []}
    for e in raw["elements"]:
        t = e.get("tags", {})
        key = f'{e["type"]}/{e["id"]}'
        if key == f"relation/{RELATION}":
            for m in e["members"]:
                if m["type"] == "way" and m["role"] in ("outer", "inner", ""):
                    features["boundary"].append([m["role"] or "outer", coords(m["geometry"])])
        elif "geometry" in e and t.get("highway"):
            features["roads"].append([key, t["highway"], coords(e["geometry"])])
        else:
            origin = e.get("center", e)
            name = " ".join((t.get("name:en") or t.get("name") or "").split())[:110]
            row = [key, name, round(origin["lon"], 6), round(origin["lat"], 6)]
            if t.get("amenity") == "school":
                features["schools"].append(row)
            elif t.get("place"):
                pop = t.get("population", "").replace(",", "").strip()
                features["places"].append(row + [t["place"], int(pop) if pop.isdecimal() else None])
    print({k: len(v) for k, v in features.items()})
    if not all(features.values()):
        raise ValueError("Missing geographic layer")
    features["timestamp"] = raw["osm3s"]["timestamp_osm_base"]
    features["relation"] = RELATION
    features["attribution"] = "© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright"
    return features


def download():
    for endpoint in ENDPOINTS:
        try:
            url = endpoint + "?" + urlencode({"data": QUERY})
            print("Fetching OSM data from", endpoint, flush=True)
            req = Request(url, headers={"User-Agent": "NelloreAccessStudy/1.0 (github.com/sveerapareddy/geospatial-education-accessibility)",
                                         "Accept-Encoding": "gzip"})
            with urlopen(req, timeout=160) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
            return project(json.loads(body))
        except (OSError, KeyError, ValueError) as exc:
            print(type(exc).__name__, str(exc)[:200], flush=True)
    raise SystemExit("No complete response. Keep the existing snapshot and try again later.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("outputs/nellore.json"))
    parser.add_argument("--input", type=Path, help="Local unmodified Overpass JSON instead of a network request")
    args = parser.parse_args()
    data = project(json.loads(args.input.read_bytes())) if args.input else download()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, separators=(",", ":"))
        out.write("\n")
    print(args.out, data["timestamp"], args.out.stat().st_size, "bytes")
