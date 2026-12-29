# Geospatial Education Accessibility Platform — Andhra Pradesh

**Sravani Veerapareddy** · Independent portfolio research · Nellore district

[Explore the Streamlit dashboard](https://sravani-school-access.streamlit.app/) · [Open the interactive map](https://sveerapareddy.github.io/geospatial-education-accessibility/) · [Read the findings](REPORT.md) · [Inspect the notebook](Study.ipynb)

How many named settlements lie within 5 km of a school on the public map? In the Nellore study area, **474 of 1,742 mapped settlement points (27.21%)** fell within that direct distance of a school feature. The snapshot contains only 61 school features. Missing facilities, duplicate representations and schools across the boundary can materially change the result.

> Each point counts once. This map measures straight-line proximity in a partial OpenStreetMap extract. It cannot measure the share of children served, walking time, school quality or actual need for a new school.

![District map and distribution of distances from settlement points to school features](screenshots/overview.png)

[Density and clusters](screenshots/patterns.png) · [Scenario comparison](screenshots/scenario.png) · [Mobile view](screenshots/mobile.png)

## Try the analysis

1. Open **Access** at 5 km and look up a settlement. Compare its nearest school and major road distances. Increase the radius to 10 km to see the point count rise to 1,167.
2. In **Patterns**, compare school features per 100 km² with clusters of nearby school features. Square 19-78 has no mapped school, yet three of its 74 settlement points lie within 5 km of one across a grid line.
3. Reset to 5 km and open **Scenario**. Adding an imaginary school at the mapped Ashok Nagar point brings 51 more points within range, from 474 to 525. Select another location to compare gains. This simulation gives every hypothetical school unlimited capacity.
4. Visit **Methods** for the assumptions. Download settlement, group and grid CSVs or a settlement GeoJSON file for independent review. The [companion map](https://sveerapareddy.github.io/geospatial-education-accessibility/) provides a smaller browser-only version of the scenario.

## How the system works

```mermaid
flowchart TD
    A["Overpass query"] --> B["Reviewed OSM snapshot"]
    B --> C["Project and clip layers"]
    C --> D["Nearest schools and roads"]
    C --> E["Grid density and clusters"]
    D --> F["One-site simulation"]
    D --> G["SQLite summaries"]
    F --> G
    E --> G
    E --> H["Streamlit maps"]
    G --> H
    G --> I["CSV and GeoJSON reports"]
    D --> J["Pages map data"]
    J --> K["Browser simulation"]
```

| Component | Responsibility |
|---|---|
| [fetch_osm.py](fetch_osm.py) · [nellore.json](nellore.json) | Select public map fields and freeze a reproducible snapshot |
| [spatial.py](spatial.py) | Use GeoPandas and Shapely for geometry, scikit-learn for KD-tree search and DBSCAN, NumPy and pandas for analysis, and SQLite for summaries |
| [cartography.py](cartography.py) · [app.py](app.py) | Render projected Plotly maps, an optional WebGL PyDeck view, controls and downloads in Streamlit |
| [build_map.py](build_map.py) · [docs/index.html](docs/index.html) | Embed the projected points, distances and simplified outline in a standalone interactive map |
| [Study.ipynb](Study.ipynb) | Reproduce findings, compare projection choices and inspect sensitivity to duplicate features and cluster settings |

## Run locally

Use Python 3.12. The bundled snapshot supports offline analysis after dependency installation. No map tokens, cloud credentials or external database are needed.

```bash
git clone https://github.com/sveerapareddy/geospatial-education-accessibility.git
cd geospatial-education-accessibility
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest discover -v
python -m streamlit run app.py
```

On Windows PowerShell, create the environment with `py -3.12 -m venv .venv` and activate with `.venv\Scripts\Activate.ps1`. Open the local URL printed by Streamlit. The primary Plotly maps work without WebGL.

### Reproduce the report

Run these commands from the repository root in the activated environment. Use a fresh output folder for each analysis. The CLI refuses to overwrite an existing SQLite file.

```bash
python spatial.py --radius 5 --out outputs/baseline
python spatial.py --radius 5 --site node/11794971490 --out outputs/scenario
python -m pip install nbconvert==7.16.6 ipykernel==6.30.1
jupyter nbconvert --to notebook --execute Study.ipynb --output-dir outputs --ExecutePreprocessor.timeout=120
```

Each CLI run writes `access.sqlite`, `settlements.csv`, `groups.csv`, `grid.csv` and `settlements.geojson`. The database stores the radius, candidate ID, snapshot time and source hash. For example, this query reproduces the two proxy groups in the scenario file.

```sql
SELECT "group", COUNT(*) AS points, SUM(in_range) AS baseline,
       SUM(newly_within) AS gained, SUM(after_within) AS simulated
FROM settlements
GROUP BY "group";
```

### Verification and deployment

- [Tests](test_spatial.py) check the snapshot, input validation, nearest distances against exhaustive calculations, group and grid totals, scenario gains, exports, maps and all four Streamlit views.
- The [verification workflow](.github/workflows/verify.yml) also executes the notebook and runs [Chromium checks](browser_check.py) against a local Streamlit server. Screenshot capture uses port 8501.
- On Streamlit Community Cloud select the repository, `main` branch, `app.py` entry point and Python 3.12. Dependencies come from [requirements.txt](requirements.txt). No secrets are required.
- Run `python build_map.py` to refresh the offline map from the validated snapshot. Open `docs/index.html` locally to check it. Publish the `docs` directory from `main` on GitHub Pages. Review [the refresh procedure](DATA.md) before changing the source data.

## Research notes and attribution

[Study design](SCOPE.md) · [Data dictionary and limitations](DATA.md) · [Methods and results](REPORT.md) · [Interview guide](INTERVIEW.md)

Geographic data and derived databases © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The OSM snapshot is dated 29 December 2026. The analysis uses public geographic features only. No student records, confidential government information or household-level data were used.

**AI assistance.** AI tools assisted with research, implementation, testing, documentation and deployment preparation. The reported counts come from the bundled data and executable calculations. This independent project has no government endorsement or field verification. Use it for learning and map-quality research. Any real planning decision would require verified school inventories, population estimates, safe travel routes, capacity and community input.
