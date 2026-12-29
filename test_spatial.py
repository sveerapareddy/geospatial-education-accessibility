"""Check geospatial arithmetic, evidence boundaries and the offline application."""
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from streamlit.testing.v1 import AppTest

from cartography import deck, figure
from fetch_osm import project, RELATION
from spatial import (CREDIT, ROOT, SOURCE, build, csv_bytes, gains, points,
                     scenario, tables, to_geojson, xy)


class AtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = build()
        cls.places = cls.bundle.places

    def test_reviewed_snapshot(self):
        study = self.bundle
        self.assertEqual(study.metadata["sha256"],
                         "660c37f78e63a7b6f6bbf9f7a2e97bab77419683a5fa08c1e0b8fef309c08e94")
        self.assertEqual((len(study.schools), len(self.places), len(study.roads)),
                         (61, 1742, 1431))
        self.assertEqual(self.places.population_tag.count(), 34)
        self.assertEqual(self.places.crs.to_epsg(), 32644)
        for layer in (study.schools, self.places):
            self.assertTrue(layer.osm.is_unique)
            self.assertTrue(layer.geometry.covered_by(study.boundary).all())
        self.assertAlmostEqual(study.boundary.area / 1e6, 10013.283, places=2)

    def test_invalid_features(self):
        row = json.loads(SOURCE.read_bytes())["places"][0]
        for invalid in ([row, row], [[*row[:2], 150, *row[3:]]],
                        [[*row[:4], "invalid", row[5]]]):
            with self.assertRaises(ValueError):
                points(invalid, self.bundle.boundary, place=True)

    def test_source_attribute_filter(self):
        raw = {"osm3s": {"timestamp_osm_base": "sample"}, "elements": [
            {"type": "relation", "id": RELATION, "members": [
                {"type": "way", "role": "outer", "geometry": []}]},
            {"type": "way", "id": 1, "geometry": [], "tags": {"highway": "primary"}},
            {"type": "node", "id": 2, "lon": 79, "lat": 14,
             "tags": {"name": " Place ", "place": "village", "population": "unknown"}},
            {"type": "way", "id": 3, "center": {"lon": 80, "lat": 14},
             "tags": {"amenity": "school", "phone": "private", "operator": "private"}}]}
        result = project(raw)
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(result["places"][0], ["node/2", "Place", 79, 14, "village", None])
        with self.assertRaises(ValueError):
            project({**raw, "remark": "incomplete response"})

    def test_tree_agrees_with_exhaustive_distances(self):
        dist = cdist(xy(self.places), xy(self.bundle.schools))
        np.testing.assert_allclose(self.places.school_km, dist.min(axis=1), atol=1e-9)
        for row in self.places.iloc[::210].itertuples():
            expected = self.bundle.roads.distance(row.geometry).min() / 1000
            self.assertAlmostEqual(row.road_km, expected)

    def test_coverage_sensitivity(self):
        counts = [int(scenario(self.places, r).in_range.sum()) for r in (1, 3, 5, 10, 20)]
        self.assertEqual(counts, [37, 218, 474, 1167, 1632])
        exact = scenario(self.places, self.places.school_km.iloc[0])
        self.assertTrue(exact.in_range.iloc[0])

    def test_bad_scenarios(self):
        for radius in (0, -5, np.nan, np.inf, 51):
            with self.assertRaises(ValueError):
                scenario(self.places, radius)
        with self.assertRaises(ValueError):
            scenario(self.places, 5, "node/unknown")

    def test_screening_and_candidate(self):
        benefits = gains(self.places, 5)
        winner = self.places.loc[benefits.idxmax(), "osm"]
        self.assertEqual(winner, "node/11794971490")
        rows, groups, cells = tables(self.bundle, 5, winner)
        self.assertEqual(int(benefits.max()), 51)
        self.assertEqual([len(rows), groups.scenario.sum(), cells.gain.sum()], [1742, 525, 51])
        self.assertTrue((rows.after_km <= rows.school_km).all())
        self.assertEqual(rows.loc[rows.osm.eq(winner), "after_km"].item(), 0)
        self.assertFalse(rows.newly_within[rows.in_range].any())
        for i in self.places.index[::119]:
            trial = scenario(self.places, 5, self.places.at[i, "osm"])
            self.assertEqual(trial.newly_within.sum(), benefits.at[i])
        self.assertEqual(gains(self.places, 50).sum(), 0)
        self.assertNotIn("after_km", self.places.columns)

    def test_grid_and_clusters(self):
        s = self.bundle
        self.assertAlmostEqual(s.grid.km2.sum(), s.metadata["area_km2"], places=5)
        self.assertEqual((len(s.grid), s.grid.schools.sum(), s.grid.places.sum()), (40, 61, 1742))
        self.assertEqual((s.grid.schools.eq(0) & s.grid.places.gt(0)).sum(), 18)
        self.assertEqual(sorted(s.schools.cluster.value_counts()), [4, 16, 41])
        self.assertEqual(s.schools.cluster.eq(-1).sum(), 41)

    def test_sql_and_no_overwrite(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "access.sqlite"
            rows, groups, cells = tables(self.bundle, 5, db_path=path)
            self.assertEqual(groups.baseline.tolist(), [469, 5])
            self.assertEqual(groups.places.tolist(), [1735, 7])
            self.assertEqual(cells.outside.sum(), (~rows.in_range).sum())
            self.assertEqual(cells.gain.sum(), 0)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT SUM(in_range) FROM settlements").fetchone(), (474,))
                self.assertEqual(db.execute("SELECT radius_km FROM metadata").fetchone(), (5,))
            with self.assertRaises(FileExistsError):
                tables(self.bundle, 10, db_path=path)

    def test_attribution_and_formats(self):
        trial = self.places.head(1).copy()
        trial["name"] = "  =1+2"
        parsed = pd.read_csv(BytesIO(csv_bytes(trial)))
        self.assertEqual(parsed.source.item(), CREDIT)
        self.assertTrue(parsed.name.item().startswith("'"))
        self.assertNotIn("geometry", parsed)
        data = json.loads(to_geojson(trial, self.bundle.metadata))
        self.assertEqual(data["source"], CREDIT)
        coords = data["features"][0]["geometry"]["coordinates"]
        np.testing.assert_allclose(coords, [trial.longitude.item(), trial.latitude.item()])

    def test_maps(self):
        self.assertEqual(len(json.loads(deck(self.bundle).to_json())["layers"]), 4)
        for view in ("Access", "Density", "Clusters"):
            fig = figure(self.bundle, view=view)
            self.assertEqual(fig.layout.yaxis.scaleanchor, "x")
            self.assertGreater(len(fig.data), 2)

    def test_dashboard_views(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        self.assertFalse(app.exception)
        for section in ("Patterns", "Scenario", "Methods"):
            app.session_state["view"] = section
            app.run()
            self.assertFalse(app.exception, section)


if __name__ == "__main__":
    unittest.main()
