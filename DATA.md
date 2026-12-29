# Data sources and field guide

The frozen [nellore.json](nellore.json) snapshot and derived geographic databases are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). **[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**. Keep this credit and license information with reused data. The app uses locally bundled features without a third-party tile service.

## Source selection

The [Overpass query](fetch_osm.py) uses one source for consistent geometry and inspectable feature identifiers. OpenStreetMap is a community map with incomplete coverage. The study area is the polygon reconstructed from [relation 2022291](https://www.openstreetmap.org/relation/2022291) in Andhra Pradesh, India.

| Layer | Selection | Snapshot |
|---|---|---|
| District outline | Boundary member ways with outer, inner or empty roles | One reconstructed extent of 10,013.28 km² |
| [Schools](https://wiki.openstreetmap.org/wiki/Tag:amenity%3Dschool) | Nodes, ways and relations tagged `amenity=school` | 35 nodes and 26 ways. Seven unnamed features |
| [Settlements](https://wiki.openstreetmap.org/wiki/Key:place) | Named nodes with one of four place tags | 1,454 villages, 281 hamlets, 6 towns, 1 city |
| [Transport context](https://wiki.openstreetmap.org/wiki/Key:highway) | Motorway, trunk, primary and secondary ways | 0 motorway, 445 trunk, 330 primary, 656 secondary ways |
| [Population](https://wiki.openstreetmap.org/wiki/Key:population) | Numeric tag on those same named nodes | Only 34 of 1,742 points. Never used as a weight |

The [district administration](https://spsnellore.ap.gov.in/demography/) reports 10,439.75 km². The difference warrants a boundary review. The application measures the OSM extent only. It cannot certify an administrative boundary. [Census of India 2011](https://censusindia.gov.in/nada/index.php/catalog/6741) settlement tables would require a verified geographic crosswalk and time alignment. [WorldPop](https://www.worldpop.org/) offers modelled population grids that would require a separate resolution, age-band, year and licensing review. Neither source is joined to these results.

## Reproduce or refresh

The snapshot's OSM database time is **2026-12-29 18:30:14 UTC**. Individual features can be much older. The reviewed JSON has SHA-256 `660c37f78e63a7b6f6bbf9f7a2e97bab77419683a5fa08c1e0b8fef309c08e94`. The standard run reads this file locally. No API key or network request is required for analysis.

To inspect a new version, run one of the following commands using an unused output path.

```bash
python fetch_osm.py --out outputs/new.json
# Alternatively, process a previously saved response to the same query
python fetch_osm.py --input original-response.json --out outputs/review.json
```

[Overpass QL](https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL) returns current data. Public instances can time out or differ in freshness. The script rejects responses with a server remark or a missing layer and refuses to overwrite files. It stores only selected fields. Do not commit raw responses, contributor metadata, contact details or addresses. Before replacing any snapshot, call `build("outputs/new.json")` from `spatial`, review changed features and tags, verify the outline and compare counts. Update the expected hash and measured results after review, rerun the notebook and tests, rebuild the Pages map and refresh screenshots.

## From source to layers

1. Keep the OSM type and numeric identifier together, such as `node/11794971490`. Prefer the English name, fall back to the local name, collapse whitespace and limit the display name to 110 characters. Strip population commas and retain digit-only values. Unknown counts stay missing.
2. Store coordinates to six decimal places in longitude, latitude order. School nodes use their own point. Overpass returns a bounding-box centre for ways and relations, which can lie away from an entrance or even outside the footprint.
3. Project WGS84 coordinates to [UTM zone 44N, EPSG 32644](https://epsg.io/32644). Rebuild the outline from linework, check its area and validity, validate point IDs, coordinates and place tags, and retain points on or inside it. Clip roads and discard zero-length results. All 61 school features, 1,742 settlement points and 1,431 selected road ways survived these spatial checks.
4. Keep one observation per distinct feature ID. Similar names and locations can still refer to one site. See the [notebook](Study.ipynb) for a duplicate sensitivity check. The word “school” in the UI always refers to a mapped feature. Operating status, age group, capacity, and current use remain unknown.

## Data dictionary

The JSON arrays use the following positional order. The top-level `timestamp`, `relation` and `attribution` identify the extract.

| Array | Fields in order |
|---|---|
| `boundary` | Ring role, list of coordinate pairs |
| `schools` | OSM key, display name, longitude, latitude |
| `places` | Same four fields, place kind, optional population |
| `roads` | OSM key, highway class, list of coordinate pairs |

The CLI creates four SQLite tables. Spatial geometry stays in memory and the settlement GeoJSON export. Query SQLite by `osm` or `cell`.

| Table | Fields and interpretation |
|---|---|
| `settlements` and `schools` | `osm`, `name`, `longitude` and `latitude` in degrees, `x_km` and `y_km` projected easting and northing, `cell` grid ID |
| `settlements` | `kind`, `group` rural or urban tag proxy, nullable `population_tag`, `nearest_osm` and `nearest_school` for the selected closest feature, `school_km` and `road_km` direct distances |
| `settlements` | `after_km` simulated nearest distance. `in_range`, `after_within` and `newly_within` are baseline, simulated and newly covered flags. SQL stores true as 1 |
| `schools` | `cluster` is the DBSCAN label. −1 indicates a feature outside any cluster |
| `grid` | `cell` uses floor(easting / 20 km) and floor(northing / 20 km). `km2` is clipped area. `schools` and `places` are counts. `schools_per_100_km2` is an area rate |
| `metadata` | Timestamp, source, hash, relation, area, input counts, `radius_km` and nullable `scenario_osm` |

The SQL summaries add per-cell `outside` and `gain`. Group exports show `category`, `places`, `baseline`, `scenario`, `gain`, `coverage_pct` for baseline, `mean_km`, `median_km` and `mean_road_km`. CSV files include credit and protect spreadsheet readers by prefixing formula-like text with an apostrophe. GeoJSON points use WGS84 and include attribution and source time.
