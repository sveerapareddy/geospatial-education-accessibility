# Interview practice · School access in Nellore

Use the examples to practise explaining the project in your own words. Describe the parts you personally tested or reviewed and be specific about AI assistance.

## A one-minute explanation

> My education and welfare background made me curious about school access in Andhra Pradesh. This project asks how close named settlement points in Nellore are to school features in a public map. I used a reproducible OpenStreetMap snapshot and measured straight-line distances after projecting the coordinates into metres. At 5 km, 474 of 1,742 points fell within range. The most important qualification is that the map contains only 61 school features and each place gets one vote regardless of population. The result tells me where to check the map first. Before discussing real investment, I would verify facilities, population, capacity and safe travel routes. AI assisted with the implementation, checks and documentation.

## Give a three-minute demonstration

1. **Show the denominator.** Open Access. Explain why each of the 1,742 dots gets equal weight. Only 34 had a numeric population tag. Treating a missing value as zero would erase most settlements from a population-weighted estimate.
2. **Move the radius.** At 5 km, 474 points fall within range. At 10 km, 1,167 do. Ask what changed on the ground. Nothing changed. The definition of “near” changed.
3. **Read a grid cell.** Open Patterns. Square 19-78 contains 74 settlement points and no mapped schools, but three points fall within 5 km of a school across a cell boundary. This illustrates the difference between density and proximity.
4. **Try one site.** Set the radius back to 5 km. In Scenario, choose Ashok Nagar, `node/11794971490`. Coverage rises from 474 to 525 points. The absolute change is 51 ÷ 1,742 × 100, or 2.93 percentage points. No pupil count can be inferred.
5. **Close with a check.** The [notebook](Study.ipynb) repeats the distance calculation on an ellipsoid. One point moves just outside the cutoff. This is a useful reason to display distances alongside pass/fail flags.

## Explain the methods

**What is GIS?** A geographic information system connects data to locations. Here settlements and schools are points, major roads are lines and the study boundary is a polygon. The common coordinate system lets us compare layers.

**Why project the data?** GPS-style WGS84 coordinates are angles. One degree of longitude spans different distances at different latitudes. UTM zone 44N represents this part of India on a local grid in metres. The analysis converts those metres to kilometres. GeoJSON and PyDeck use longitude and latitude for display.

**How do you calculate distance?** On the projected grid, subtract the two eastings and the two northings. Square both differences, add them and take the square root. A 3 km eastward difference and a 4 km northward difference produce a direct distance of 5 km. A river or railway could make the actual route much longer.

**Why a KD-tree?** It organizes school points by position so a nearest-neighbour query can skip regions that cannot improve its current answer. With 1,742 points and 61 school features, all 106,262 pairs are also manageable. The tests calculate every pair independently to check the tree. For roads, a spatial index searches line geometries because the nearest spot can lie between two vertices.

**How is density calculated?** Divide the number of school features in a grid cell by the cell area in square kilometres and multiply by 100. Edge cells get clipped at the study boundary. Three features in 13.54 km² yield a higher rate than sixteen in 400 km². Always inspect the count and area together.

**What does DBSCAN do?** It groups nearby points connected through dense neighbourhoods. Here a core school has at least four features including itself within 5 km. Border features can join a cluster through a core point. A label of −1 means the feature remained unclustered. The 5 km setting yielded clusters of 16 and 4. At 3 km only one cluster of 15 remained. These are patterns in the map, with no information about student demand.

**How does the simulation work?** For every settlement, compare the original nearest-school distance with the distance to the hypothetical site and retain the smaller number. Count only points moving from outside to inside the radius. If a point moves from 4 km to 1 km, its distance improves but it adds zero to the gain. A move from 7 km to 5 km adds one.

**What does SQL add?** SQLite preserves the rows, feature counts and analysis settings together. Grouped queries calculate baseline and scenario totals. A left join from grid cells to settlements keeps empty cells visible. The [README](README.md) includes a query to practise.

## Prepare for critical questions

**Can we conclude urban children have better access?** The seven town and city points showed shorter median distances than the 1,735 hamlet and village points. One urban observation shifts the percentage by 14.29 points. The tags, uneven mapping coverage and absence of population weights prevent a conclusion about children.

**Should a school be built at Ashok Nagar?** The score measures additional mapped points within a radius. A missing existing school could make the gain look large. The next step is to verify local facilities, neighbouring schools and routes with independent data. A real proposal would also need demand, land, cost, capacity and community review.

**What did you personally contribute?** Explain truthfully how the topic relates to your work, which analyses you can reproduce, what you independently examined and where AI supported the work. A good preparation exercise is to reproduce 474 in SQL, change the radius, then explain why the denominator remains fixed. Avoid claiming a field survey or personal authorship of work you did not perform.

## Check your understanding

Before an interview, try these without reading the answers above.

- Why does a cell with zero schools sometimes have points within 5 km of a school?
- If a new site shortens everyone’s distance but nobody crosses the threshold, what happens to the gain?
- Which would change the interpretation more here, an 8 metre projection difference or an unrecorded school? Explain the evidence you would need to decide.

For the last question, the projection comparison changed one classification. The effect of an unrecorded school depends on its location. A nearby cluster of previously uncovered points could change substantially, while an already well-covered area might barely change. That uncertainty is precisely why the map audit matters.
