"""Interactive views over the fixed district snapshot. Run streamlit run app.py."""
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cartography import GOLD, INK, TEAL, deck, figure
from spatial import SOURCE, build, csv_bytes, gains, tables, to_geojson

REPO = "https://github.com/sveerapareddy/geospatial-education-accessibility"
ATTR = "[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)"
st.set_page_config(page_title="School access · Nellore", page_icon="🗺️", layout="wide")
st.html("""
<style>
[data-testid="stMainBlockContainer"]{max-width:1180px;padding:4rem 2.25rem 2rem}
[data-testid="stVerticalBlock"]{gap:.85rem}
[data-testid="stButtonGroup"] button{min-height:42px}
[data-testid="stButtonGroup"] button p{font-weight:620}
[data-testid="stVerticalBlockBorderWrapper"]{box-shadow:none}
[data-testid="stHeading"] h2{font:650 1.35rem/1.25 sans-serif;color:#123c38;padding:.15rem 0}
[data-testid="stHeading"] h3{font:650 1.12rem/1.25 sans-serif;color:#123c38;padding:.15rem 0}
[data-testid="stWidgetLabel"] p{font-weight:620;color:#244d46}
[data-testid="stMarkdownContainer"] a{color:#126b60}
.na-top{display:flex;align-items:center;border-bottom:1px solid #d4e0da;padding:0 0 13px;color:#143e35}
.na-top b{font-size:17px;letter-spacing:-.5px}
.na-top i{display:block;height:24px;width:24px;margin-right:11px;background:linear-gradient(130deg,#00675d 0 42%,#f8d075 42% 58%,#155146 58%);border-radius:6px 12px 6px 12px;transform:rotate(-12deg)}
.na-top span{margin-left:auto;font-size:.9rem;color:#506760}
.na-hero h1{font:600 clamp(32px,4vw,50px)/1.12 Georgia,serif;letter-spacing:-1.2px;color:#123c38;padding:.4rem 0}
.na-hero p{font-size:1.04rem;color:#405e56;margin:0;line-height:1.45}
.na-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));background:#123e38;color:#fff;border-radius:14px;padding:19px 0}
.na-stats div{padding:0 22px;border-left:1px solid #4c726b}
.na-stats div:first-child{border:none}
.na-stats span{display:block;font-size:.9rem;line-height:1.25;color:#e0ede8;margin:0 0 6px}
.na-stats b{font-size:1.85rem;line-height:1.18;letter-spacing:-.6px;font-variant-numeric:tabular-nums}
.na-stats div:last-child b{color:#ffdb8a}
.na-hint{font-size:1rem;line-height:1.5;color:#123e38;background:#ebf4ef;border-left:4px solid #007364;border-radius:0 10px 10px 0;padding:15px 17px}
.na-legend{display:flex;gap:10px 17px;flex-wrap:wrap;font-size:14px;color:#334f49}
.na-legend b{margin-right:4px;font-size:17px;line-height:1}
@media(max-width:720px){
[data-testid="stMainBlockContainer"]{padding:3.7rem 1rem 1.6rem}
.na-top b{font-size:15px}.na-top span{font-size:.77rem}
.na-stats{grid-template-columns:1fr 1fr;gap:16px 0;padding:15px 0}
.na-stats div{padding:0 13px}.na-stats b{font-size:1.5rem}
.na-stats div:nth-child(3){border:none}.na-stats span{font-size:.8rem}
.na-hero p{font-size:.97rem}
[data-testid="stButtonGroup"] button{padding:4px 8px}
}
</style>""")


@st.cache_resource
def load(file_stamp):
    return build()


def stats(items):
    st.html('<div class="na-stats">' + "".join(
        f"<div><span>{escape(label)}</span><b>{escape(str(value))}</b></div>"
        for label, value in items) + "</div>")


def hint(text):
    st.html(f'<div class="na-hint">{escape(text)}</div>')


def chart(fig, *, interactive=False):
    st.plotly_chart(fig, theme=None, width="stretch",
                    config={"displayModeBar":"hover" if interactive else False,
                            "scrollZoom":False,"displaylogo":False,"responsive":True})


def map_panel(study, radius, *, candidate=None):
    legend = (f'<span><b style="color:{TEAL}">●</b>Within {radius} km</span>'
              f'<span><b style="color:{GOLD}">●</b>Beyond {radius} km</span>'
              f'<span><b style="color:{INK}">◆</b>School</span>')
    if candidate:
        legend += '<span><b style="color:#7253B9">★</b>New site & gains</span>'
    else:
        legend += '<span><b style="color:#6c8079">━</b>Main road</span>'
    st.html('<div class="na-legend">'+legend+'</div>')
    chart(figure(study,radius,candidate=candidate),interactive=True)
    st.caption(ATTR + " · Hover or tap for details. Use the plot controls to zoom.")


def explore(study, radius, rows, groups):
    stats([("Mapped schools",f"{len(study.schools):,}"),("Settlement points",f"{len(rows):,}"),
           ("Median distance",f"{rows.school_km.median():.1f} km"),
           (f"Within {radius} km",f"{rows.in_range.mean():.1%}")])
    left,right=st.columns([1.5,1],gap="large")
    with left:
        st.subheader("District map")
        map_panel(study,radius)
    with right:
        st.subheader("How far is the nearest school?")
        st.caption("Settlement counts by direct distance · All mapped places")
        cuts = [0,1,3,5,10,20,np.inf]
        labels = ["0–1","1–3","3–5","5–10","10–20","Over 20"]
        counts = pd.cut(rows.school_km, bins=cuts, labels=labels, include_lowest=True).value_counts(sort=False)
        fig=go.Figure(go.Bar(y=labels,x=counts.to_numpy(),orientation="h",
                 marker_color=[TEAL if upper<=radius else GOLD if lower>=radius else "#617775"
                               for lower,upper in zip(cuts,cuts[1:])],
                 text=counts.to_numpy(),textposition="outside",cliponaxis=False,
                 hovertemplate="%{y} km · %{x} places<extra></extra>"))
        fig.update_layout(height=237,bargap=.34,margin=dict(t=5,l=5,r=34,b=10),font=dict(color=INK,size=13),
                          yaxis=dict(autorange="reversed",type="category",ticksuffix=" km"),
                          xaxis=dict(visible=False,range=[0,max(1,counts.max())*1.1]))
        chart(fig)
        hint(f"{int(rows.in_range.sum()):,} of {len(rows):,} mapped places are within {radius} km of a mapped school. "
             "Each place counts once, regardless of population.")
        st.subheader("Settlement types")
        for g in groups.itertuples():
            st.write(f"**{g.category}** · {g.baseline:,} of {g.places:,} within range ({g.coverage_pct:.1f}%)")
        st.caption("Villages and hamlets form the rural proxy. Towns and cities form the urban proxy. OSM tags are not census classes.")
    with st.expander("Browse the school map in PyDeck"):
        if st.toggle("Load geographic map",value=False):
            st.pydeck_chart(deck(study,radius),height=490)
            st.caption(ATTR + " · Geographic coordinates. Requires WebGL.")
    st.subheader("Look up a settlement")
    options = rows.sort_values(["name","osm"]).set_index("osm")
    place = st.selectbox("Mapped place", options.index,format_func=lambda k:f"{options.at[k,'name']} · {k}")
    result = options.loc[place]
    st.write(f"Nearest mapped school · **{escape(result.nearest_school)}** · {result.school_km:.2f} km")
    st.caption(f"[Place on OSM](https://www.openstreetmap.org/{place}) · "
               f"[School on OSM](https://www.openstreetmap.org/{result.nearest_osm}) · "
               f"Selected road network {result.road_km:.2f} km away in a straight line.")


def patterns(study, radius, rows, groups, cells):
    s = study.schools
    stats([("Mapped area",f"{study.metadata['area_km2']:,.0f} km²"),
           ("Schools / 100 km²",f"{len(s)*100/study.metadata['area_km2']:.2f}"),
           ("School clusters",s[s.cluster.ge(0)].cluster.nunique()),
           (f"Beyond {radius} km",f"{int((~rows.in_range).sum()):,}")])
    a,b = st.columns([1.45,1],gap="large")
    with a:
        view = st.radio("Map layer",["Density","Clusters"],horizontal=True)
        chart(figure(study,radius,view=view),interactive=True)
        st.caption(ATTR)
    with b:
        if view=="Density":
            st.subheader("Mapped schools per 100 km²")
            st.write("Cream cells have zero mapped schools. Teal darkens across three bands, below 1, 1 to under 3, and 3 or more. Each diamond marks a school.")
            st.caption("20 km squares are clipped at the boundary. A small edge fragment can have a high rate from a single mapped feature.")
        else:
            st.subheader("Where schools cluster")
            st.write("Teal schools belong to a cluster. Amber marks the rest. A core point needs four mapped schools including itself within 5 km. Linked neighbourhoods can extend farther.")
            st.caption("DBSCAN uses a fixed distance independent of the access slider. A mapped cluster says nothing about capacity.")
        st.subheader("Road context")
        st.write("Median direct distance to the nearest selected major road by school proximity.")
        for mask,label in [(rows.in_range,"Within"),(~rows.in_range,"Beyond")]:
            distances=rows.loc[mask,"road_km"]
            val = f"{distances.median():.2f} km" if len(distances) else "No observations"
            st.write(f"**{label} {radius} km** · {val} ({len(distances):,} places)")
        hint("Long distances may reflect missing schools or sparse map coverage. Check the local inventory before drawing conclusions.")
    st.subheader("Cells with the most places beyond the radius")
    st.dataframe(cells[["cell","km2","places","schools","outside","schools_per_100_km2"]].round(2),
                 hide_index=True,width="stretch",height=248)
    st.download_button("Grid CSV",csv_bytes(cells.assign(radius_km=radius)),"nellore-grid.csv","text/csv")


def simulate(study, radius):
    sites=study.places.copy()
    sites["gain"]=gains(sites,radius)
    sites=sites.sort_values(["gain","name","osm"],ascending=[False,True,True]).set_index("osm")
    chosen=st.selectbox("Hypothetical site at a settlement point",sites.index,
                        format_func=lambda k:f"{sites.at[k,'name']} · +{sites.at[k,'gain']} places · {k}")
    rows,groups,_=tables(study,radius,chosen)
    stats([("Current reach",f"{rows.in_range.mean():.1%}"),("Scenario reach",f"{rows.after_within.mean():.1%}"),
           ("Newly within range",int(rows.newly_within.sum())),
           ("Change",f"+{rows.newly_within.mean()*100:.1f} pp")])
    left,right=st.columns([1.5,1],gap="large")
    with left:
        map_panel(study,radius,candidate=chosen)
    with right:
        st.subheader("One additional school")
        st.write("The list starts with the largest gain in covered points. Change the place to compare other scenarios. The purple ring shows the selected radius.")
        hint(f"At {sites.at[chosen,'name']}, one hypothetical site would bring {int(rows.newly_within.sum()):,} "
             f"additional settlement points within {radius} km. This measures geographic reach only.")
        for r in groups.itertuples():
            st.write(f"**{r.category}** · {r.baseline} → {r.scenario} of {r.places}")
        st.caption("pp = percentage points. No assessment of land, enrolment, transport, capacity or cost. This is a sensitivity exercise.")
    st.subheader("Places newly within range")
    if rows.newly_within.any():
        st.dataframe(rows.loc[rows.newly_within,["name","kind","school_km","after_km"]].round(2),
                     hide_index=True,width="stretch")
    else:
        st.info("This site adds no newly covered places at the chosen radius. Try another site or radius.")
    return rows,groups,chosen


def exports(study,rows,groups,radius,candidate):
    st.subheader("Download the comparison")
    info = dict(radius_km=radius, scenario_site=candidate or "none", snapshot=study.metadata["timestamp"])
    saved = rows.assign(**info)
    a,b,c=st.columns(3)
    a.download_button("Places CSV",csv_bytes(saved),"nellore-places.csv","text/csv",width="stretch")
    b.download_button("Places GeoJSON",to_geojson(saved,study.metadata),"nellore-places.geojson","application/geo+json",width="stretch")
    c.download_button("Group summary",csv_bytes(groups.assign(**info)),"nellore-groups.csv","text/csv",width="stretch")
    st.caption("GeoJSON coordinates use WGS84. Distances use kilometres. Downloads preserve source attribution.")


def methods(study):
    m=study.metadata
    st.subheader("What the map measures")
    st.write(f"OpenStreetMap snapshot · {m['timestamp']} · [Nellore district relation](https://www.openstreetmap.org/relation/2022291)")
    st.write(f"Of {m['raw_schools']:,} school features and {m['raw_places']:,} named place points returned, "
             f"{len(study.schools):,} schools and {len(study.places):,} places fall inside or on the reconstructed district boundary.")
    st.write(f"Only {study.places.population_tag.notna().sum():,} settlement points have a numeric population tag. "
             "Dates and definitions vary. We give every location equal weight. This cannot estimate the share of children served.")
    st.subheader("From coordinates to distance")
    st.write("The pipeline projects public coordinates to UTM zone 44N, finds nearest school points and measures distance to mapped motorway, trunk, primary and secondary road lines. "
             "A way or relation uses its bounding-box centre. A school can have several mapped objects. Schools outside the study boundary are excluded.")
    st.write("A point counts as within range when its direct distance is at most the selected radius. This radius is a scenario input, not a policy standard. "
             "Travel time, bridges, service quality, places available and grade levels require additional data.")
    hint("Validate any apparent gap through a school inventory and consultation with local communities. The map cannot determine school assignments.")
    st.markdown(f"[Source notes]({REPO}/blob/main/DATA.md) · [Research report]({REPO}/blob/main/REPORT.md) · [Notebook]({REPO}/blob/main/Study.ipynb)")


def main():
    try:
        study=load(SOURCE.stat().st_mtime_ns)
    except (ValueError, OSError, KeyError) as exc:
        st.error(f"Cannot read the study snapshot. Check DATA.md before rebuilding. {type(exc).__name__}")
        return
    st.html("""<div class="na-top"><i></i><b>Education atlas</b><span>Andhra Pradesh · India</span></div>
    <div class="na-hero"><h1>School access in Nellore</h1>
    <p>Straight-line distances to a partial school map. Unmapped schools and actual travel routes can change the picture.</p></div>""")
    nav,scale=st.columns([1.6,1],gap="large")
    mode=nav.segmented_control("Explore",["Access","Patterns","Scenario","Methods"],
                               default="Access",required=True,key="view",width="stretch")
    radius=scale.select_slider("Distance to a mapped school", options=[1,3,5,10,20],
                               value=5,format_func=lambda x:f"{x} km")
    rows,groups,cells=tables(study,radius)
    chosen=None
    if mode=="Access":
        explore(study,radius,rows,groups)
    elif mode=="Patterns":
        patterns(study,radius,rows,groups,cells)
    elif mode=="Scenario":
        rows,groups,chosen=simulate(study,radius)
    else:
        methods(study)
    exports(study,rows,groups,radius,chosen)
    st.divider()
    st.caption(f"{ATTR} · [Sravani Veerapareddy]({REPO}) · Independent research prototype developed with AI assistance")


main()
