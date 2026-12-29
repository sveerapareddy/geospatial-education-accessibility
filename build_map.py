"""Refresh the offline map from the same validated snapshot as Streamlit."""
import json
from pathlib import Path
import shapely
from spatial import build


def extract(study):
    # The outline is visual only. Keep analytical point precision for radius tests.
    paths = []
    for polygon in shapely.get_parts(study.boundary.simplify(180)):
        for ring in shapely.get_rings(polygon):
            paths.append([[round(x/1000, 3), round(y/1000, 3)] for x, y in ring.coords])
    rows = study.places.sort_values(["name", "osm"])
    return dict(extent=[v/1000 for v in study.boundary.bounds], paths=paths,
                date=study.metadata["timestamp"][:10],
                places=[[p.name, p.osm, p.x_km, p.y_km, p.school_km] for p in rows.itertuples()],
                schools=study.schools[["x_km", "y_km"]].values.tolist())


if __name__ == "__main__":
    site = Path(__file__).parent / "docs" / "index.html"
    html = site.read_text(encoding="utf-8")
    a, b = "// BEGIN EXTRACT", "// END EXTRACT"
    if html.count(a) != 1 or html.count(b) != 1:
        raise ValueError("Map template markers missing")
    content = json.dumps(extract(build()), ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    content = content.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    site.write_text(html.split(a)[0] + a + "\nconst data=" + content + ";\n" + b + html.split(b)[1],
                    encoding="utf-8")
