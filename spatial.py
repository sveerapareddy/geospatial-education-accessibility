"""Nellore proximity analysis. All metric calculations use UTM zone 44N."""
import argparse
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely as sh
from sklearn.cluster import DBSCAN
from sklearn.neighbors import KDTree

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "nellore.json"
CRS = "EPSG:32644"
CREDIT = "© OpenStreetMap contributors · ODbL 1.0 · https://www.openstreetmap.org/copyright"
CATEGORIES = {"hamlet": "Rural proxy", "village": "Rural proxy",
              "town": "Urban proxy", "city": "Urban proxy"}


@dataclass
class Study:
    boundary: object
    schools: gpd.GeoDataFrame
    places: gpd.GeoDataFrame
    roads: gpd.GeoDataFrame
    grid: gpd.GeoDataFrame
    metadata: dict


def project_lines(segments):
    series = gpd.GeoSeries([sh.LineString(xy) for xy in segments], crs=4326)
    if series.empty or not series.is_valid.all():
        raise ValueError("Empty or invalid linework")
    return series.to_crs(CRS)


def district(segments):
    lines = project_lines([xy for _, xy in segments])
    area = sh.build_area(lines.union_all())
    if area.is_empty or not area.is_valid or area.area < 1e9:
        raise ValueError("District rings did not form a usable polygon")
    return area


def points(data, boundary, *, place):
    columns = ["osm", "name", "longitude", "latitude"] + (["kind", "population_tag"] if place else [])
    df = pd.DataFrame(data, columns=columns).sort_values("osm").reset_index(drop=True)
    if df.empty or df.osm.duplicated().any() or df.osm.isna().any():
        raise ValueError("Missing or duplicate OSM keys")
    if not (df.longitude.between(77, 82) & df.latitude.between(12, 17)).all():
        raise ValueError("Coordinate out of study range")
    df["name"] = df.name.str.strip()
    if place:
        if not df.kind.isin(CATEGORIES).all() or df.name.eq("").any():
            raise ValueError("Unsupported or unnamed settlement")
        df["group"] = df.kind.map(CATEGORIES)
    else:
        df.loc[df.name.eq(""), "name"] = "Unnamed school"
    geo = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.longitude, df.latitude),
                           crs=4326).to_crs(CRS)
    geo = geo[geo.geometry.covered_by(boundary)].reset_index(drop=True)
    if geo.empty:
        raise ValueError("No points inside boundary")
    geo["x_km"], geo["y_km"] = geo.geometry.x / 1000, geo.geometry.y / 1000
    return geo


def xy(frame):
    return frame[["x_km", "y_km"]].to_numpy(dtype=float)


def density_grid(boundary, schools, places, side=20000):
    """Cells use a fixed UTM origin. Floor division assigns edge points once."""
    xmin, ymin, xmax, ymax = boundary.bounds
    indices = [(i, j) for i in range(int(xmin // side), int(xmax // side) + 1)
               for j in range(int(ymin // side), int(ymax // side) + 1)]
    cells = [sh.box(i*side, j*side, (i+1)*side, (j+1)*side) for i, j in indices]
    grid = gpd.GeoDataFrame({"cell": [f"{i}-{j}" for i, j in indices]},
                            geometry=sh.intersection(cells, boundary), crs=CRS)
    grid = grid[grid.area > 0].copy()
    grid["km2"] = grid.area / 1e6
    for frame, label in [(schools, "schools"), (places, "places")]:
        frame["cell"] = [f"{int(x // side)}-{int(y // side)}"
                         for x, y in zip(frame.geometry.x, frame.geometry.y)]
        grid[label] = grid.cell.map(frame.cell.value_counts()).fillna(0).astype(int)
        if grid[label].sum() != len(frame):
            raise ValueError("Unassigned grid point")
    grid["schools_per_100_km2"] = grid.schools * 100 / grid.km2
    return grid.reset_index(drop=True)


def build(path=SOURCE):
    content = Path(path).read_bytes()
    data = json.loads(content)
    if data["relation"] != 2022291:
        raise ValueError("Unexpected study area")
    boundary = district(data["boundary"])
    schools = points(data["schools"], boundary, place=False)
    places = points(data["places"], boundary, place=True)
    roads = gpd.GeoDataFrame({"osm": [x[0] for x in data["roads"]],
                              "class": [x[1] for x in data["roads"]]},
                             geometry=project_lines([x[2] for x in data["roads"]]))
    roads.geometry = roads.intersection(boundary)
    roads = roads[roads.length > 0].copy()
    if roads.empty:
        raise ValueError("No selected road segments")
    tree = sh.STRtree(roads.geometry.to_numpy())
    lines = roads.geometry.to_numpy()[tree.nearest(places.geometry.to_numpy())]
    places["road_km"] = sh.distance(places.geometry.to_numpy(), lines) / 1000
    distances, indices = KDTree(xy(schools)).query(xy(places), k=1)
    places["school_km"] = distances[:, 0]
    places["nearest_osm"] = schools.osm.to_numpy()[indices[:, 0]]
    places["nearest_school"] = schools.name.to_numpy()[indices[:, 0]]
    schools["cluster"] = DBSCAN(eps=5.0, min_samples=4, algorithm="kd_tree").fit_predict(xy(schools))
    grid = density_grid(boundary, schools, places)
    metadata = {"timestamp": data["timestamp"], "source": CREDIT, "sha256": sha256(content).hexdigest(),
                "relation": data["relation"], "area_km2": boundary.area / 1e6,
                "raw_schools": len(data["schools"]), "raw_places": len(data["places"]),
                "raw_roads": len(data["roads"])}
    return Study(boundary, schools, places, roads, grid, metadata)


def scenario(places, radius, candidate=None):
    """The denominator is unchanged. Only the simulated distances may decrease."""
    if not np.isfinite(radius) or not 0 < radius <= 50:
        raise ValueError("Use a positive radius up to 50 km")
    df = places.copy()
    df["after_km"] = df.school_km
    if candidate is not None:
        site = df.loc[df.osm.eq(candidate)]
        if len(site) != 1:
            raise ValueError("Choose an existing place ID")
        distance = np.linalg.norm(xy(df) - xy(site)[0], axis=1)
        df["after_km"] = np.minimum(df.school_km, distance)
    df["in_range"] = df.school_km <= radius
    df["after_within"] = df.after_km <= radius
    df["newly_within"] = df.after_within & ~df.in_range
    return df


def tables(study, radius, candidate=None, db_path=":memory:"):
    """Run aggregate SQL for the dashboard, CSV report and optional local SQLite file."""
    rows = scenario(study.places, radius, candidate)
    if str(db_path) != ":memory:":
        Path(db_path).touch(exist_ok=False)
    with closing(sqlite3.connect(db_path)) as db:
        for name, geo in [("settlements", rows), ("schools", study.schools), ("grid", study.grid)]:
            pd.DataFrame(geo.drop(columns="geometry")).to_sql(name, db, index=False)
        pd.DataFrame([{**study.metadata, "radius_km":radius, "scenario_osm":candidate}]).to_sql(
            "metadata", db, index=False)
        groups = pd.read_sql_query("""
            SELECT "group" AS category, COUNT(*) AS places, SUM(in_range) AS baseline,
                   SUM(after_within) AS scenario, SUM(newly_within) AS gain,
                   AVG(school_km) AS mean_km, AVG(road_km) AS mean_road_km
            FROM settlements GROUP BY "group" ORDER BY category
        """, db)
        cells = pd.read_sql_query("""
            SELECT g.*, COALESCE(SUM(1-s.in_range), 0) AS outside,
                   COALESCE(SUM(s.newly_within), 0) AS gain
            FROM grid g LEFT JOIN settlements s USING(cell)
            GROUP BY g.cell ORDER BY outside DESC, g.cell
        """, db)
    groups["coverage_pct"] = groups.baseline / groups.places * 100
    groups["median_km"] = groups.category.map(rows.groupby("group").school_km.median())
    return rows, groups, cells


def csv_bytes(table):
    """Prevent spreadsheet formula execution when names come from public map tags."""
    frame = pd.DataFrame(table.drop(columns="geometry", errors="ignore")).copy()
    frame["source"] = CREDIT
    for col in frame.select_dtypes(include=["object", "string"]):
        frame[col] = frame[col].map(lambda x: "'" + x if isinstance(x, str)
                                   and x.lstrip().startswith(("=", "+", "-", "@")) else x)
    return frame.to_csv(index=False, float_format="%.6f").encode("utf-8-sig")


def to_geojson(frame, meta):
    geo = json.loads(frame.to_crs(4326).to_json(drop_id=True))
    geo["source"] = CREDIT
    geo["snapshot"] = meta["timestamp"]
    return json.dumps(geo, ensure_ascii=False, allow_nan=False).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radius", type=float, default=5)
    parser.add_argument("--site", help="Hypothetical site at a mapped place, e.g. node/123")
    parser.add_argument("--out", type=Path, default=Path("outputs/study"))
    args = parser.parse_args()
    study = build()
    args.out.mkdir(parents=True, exist_ok=True)
    rows, groups, cells = tables(study, args.radius, args.site, args.out / "access.sqlite")
    print(study.metadata)
    print(groups.to_string(index=False))
    for label, table in [("settlements", rows), ("groups", groups), ("grid", cells)]:
        (args.out / f"{label}.csv").write_bytes(csv_bytes(table))
    (args.out / "settlements.geojson").write_bytes(to_geojson(rows, study.metadata))


def gains(places, radius):
    """Count currently uncovered neighbours of each mapped place, including itself."""
    outside = places[places.school_km.gt(radius)]
    if outside.empty:
        return pd.Series(0, index=places.index)
    counts = KDTree(xy(outside)).query_radius(xy(places), r=radius, count_only=True)
    return pd.Series(counts, index=places.index)
