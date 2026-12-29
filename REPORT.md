# What can a partial school map tell us about Nellore?

**Sravani Veerapareddy · Geospatial Education Accessibility Platform · Andhra Pradesh**

## Summary

On 29 December 2026, the public map extract contained 61 school features and 1,742 named settlement points inside the study boundary. **474 points (27.21%) fell within 5 km of a mapped school** using projected straight-line distance. This result describes the map. It cannot tell us how many children can attend school. The strongest immediate application is to decide which parts of the map need independent verification.

[Reproduce the calculations](Study.ipynb) · [Data and licensing](DATA.md) · [Interactive application](https://sravani-school-access.streamlit.app/)

## Study design

The unit of analysis is a named settlement point. A city and a hamlet each contribute one observation. The denominator includes every retained point, irrespective of whether its population is known. The school layer includes both mapped nodes and centres of mapped outlines. No enrolment data, personal information or synthetic baseline records enter the study.

GeoPandas projects the data to UTM zone 44N. A scikit-learn KD-tree finds each settlement’s nearest school point. A Shapely spatial index finds the nearest selected major road segment. The analysis reports the direct distance to each in kilometres. It cannot reconstruct a route between them.

For a chosen radius, a point counts as within range when its unrounded nearest distance is less than or equal to the radius. The coverage percentage is 100 times the count within range divided by all points in the group. The radius is an exploratory setting. There is no policy threshold in this analysis.

## Results

### 1. Distance depends on the question

The median direct distance was **7.62 km**. The middle half ranged from 4.73 to 11.64 km and the 90th percentile was 17.03 km. Changing the radius from 5 to 10 km brings 693 more mapped points within range without adding a single facility.

| Radius | Rural proxy (1,735) | Urban proxy (7) | All points (1,742) | Share |
|---:|---:|---:|---:|---:|
| 1 km | 34 | 3 | 37 | 2.12% |
| 3 km | 214 | 4 | 218 | 12.51% |
| 5 km | 469 | 5 | 474 | 27.21% |
| 10 km | 1,161 | 6 | 1,167 | 66.99% |
| 20 km | 1,625 | 7 | 1,632 | 93.69% |

Village and hamlet points had a median of 7.65 km and 27.03% fell within 5 km. Town and city points had a median of 2.11 km and 71.43% fell within range. **Moving one urban point across the cutoff changes that percentage by 14.29 percentage points.** Unequal mapping effort, a very small urban group and the use of a single point for a whole city make a population-level comparison unreliable. These categories come from map tags. No official rural or urban classification was applied.

### 2. School proximity and road proximity differ

The median distance to a selected major road was 0.421 km for the 474 points within 5 km of a mapped school and 0.382 km for the 1,268 outside. A nearby major road may have no safe crossing or direct connection to school. The road layer excludes local streets and footpaths. The figures provide context only. They cannot explain the school distances or support an inference about walking time.

### 3. Sparse cells and concentrations warrant different checks

The 10,013.28 km² study polygon contains **0.61 mapped school features per 100 km²**. The fixed 20 km grid produces 40 clipped cells. Of the 21 cells with zero school features, 18 contain settlement points. A school in another cell can still be nearby because the distance search crosses grid lines.

| Cell | Area (km²) | School features | Settlement points | Beyond 5 km | Why inspect it? |
|---|---:|---:|---:|---:|---|
| 19-80 | 400.00 | 4 | 160 | 125 | Largest count beyond the threshold |
| 19-78 | 400.00 | 0 | 74 | 71 | Three points fall within range of a school in another cell |
| 20-82 | 13.54 | 3 | 3 | 0 | A small clipped area inflates the rate to 22.16 per 100 km² |
| 19-79 | 400.00 | 16 | 85 | 46 | A high count and substantial distances coexist |

DBSCAN groups nearby school features. A core point needs four features, including itself, in a 5 km neighbourhood. At that setting, two clusters contain 16 and 4 features. The remaining 41 fall outside clusters. Reducing the neighbourhood to 3 km produces one cluster of 15. Increasing it to 8 km produces three of sizes 25, 4 and 4. The access slider leaves this analysis fixed at 5 km so the two questions stay separate. Neither cluster membership nor density establishes school capacity.

### 4. One hypothetical school

For each possible site at a settlement point, count currently out-of-range points within 5 km of that site. For the selected site, each new distance is the smaller of the baseline distance and the direct distance to the candidate. The denominator stays fixed.

At [Ashok Nagar, node/11794971490](https://www.openstreetmap.org/node/11794971490), the largest simulated gain was **51 points**. All 51 were village or hamlet features. The count rose from 474 to 525, or 27.21% to 30.14% (**+2.93 percentage points**). Three other candidates tied at 47. This search considered only the 1,742 mapped points. It assigned unlimited capacity to the imaginary school and no cost to distance within the radius. Missing schools and dense place labels could drive the ranking. There is no claim that Ashok Nagar needs or could accommodate a school.

## Robustness and uncertainty

- **Geometry.** Recalculating all nearest distances on the WGS84 ellipsoid changed the maximum pointwise distance by 8.07 metres. One feature, `node/5484247231`, moved from 4.99918 to 5.00048 km, so the within-range count fell to 473. Near-cutoff classifications deserve extra care.
- **Duplication.** Six repeated school names appeared within 102.4 metres of their namesakes after rounding to one decimal place. Keeping the first feature per exact name and all unnamed features left 55 schools and 474 points in range. Collapsing identical name and coordinate triples among settlements separately yielded 474 of 1,741. Identical names alone cannot prove two schools are one.
- **Completeness.** Seven school features lacked names. Facilities outside the polygon were excluded. Both missing and cross-boundary facilities can make mapped distances too large. Duplicate, inactive or incorrectly tagged schools can also make the map look better served than it is. Only 34 settlement points had numeric population tags.
- **Inference.** The records form a snapshot of volunteered map features. Inclusion probabilities are unknown and neighbouring points share local conditions. A conventional sampling confidence interval would miss the principal sources of uncertainty, so this study reports sensitivity checks and counts.

## Recommended next step

Begin a **map audit** in cells 19-80 and 19-78 and include a comparison area with many mapped schools. Check the study boundary, match facilities to a current licensed school inventory, reconcile duplicate representations and examine neighbouring districts. Then assess age-specific population, safe walkable routes, seasonal barriers, school type and available seats with local partners. Report changes in the conclusions at each stage before discussing any site or transport investment.

[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) · Independent portfolio study prepared with AI assistance. No government endorsement or field validation is implied.
