"""Two basemap-free views. Geometry is projected for Plotly and geographic for PyDeck."""
from html import escape
import math

import geopandas as gpd
import numpy as np
import plotly.graph_objects as go
import pydeck as pdk
import shapely as sh

from spatial import CRS, scenario

INK = "#123C38"
TEAL = "#09746A"
GOLD = "#B86909"
PURPLE = "#7253B9"
PAPER = "#EAF2F0"


def parts(geo, kind):
    if geo.geom_type == kind:
        yield geo
    elif hasattr(geo, "geoms"):
        for obj in geo.geoms:
            yield from parts(obj, kind)


def outline(fig, geo, fill, line, width=1, tip=None):
    for polygon in parts(geo, "Polygon"):
        rings = [polygon.exterior, *polygon.interiors]
        coords = np.concatenate([np.vstack([np.asarray(r.coords)/1000, [np.nan, np.nan]]) for r in rings])
        fig.add_trace(go.Scatter(x=coords[:, 0], y=coords[:, 1], mode="lines",
                                line=dict(color=line, width=width), fill="toself",
                                fillcolor=fill, hoveron="fills", hoverinfo="skip" if not tip else "text",
                                text=tip, showlegend=False))


def points(fig, frame, name, shade, size, hover, symbol="circle", opacity=1.0):
    if len(frame):
        fig.add_trace(go.Scatter(x=frame.x_km, y=frame.y_km, mode="markers", name=name,
                                 text=hover, hovertemplate="%{text}<extra></extra>",
                                 marker=dict(color=shade, size=size, opacity=opacity, symbol=symbol,
                                             line=dict(width=.7, color="white"))))


def figure(study, radius=5, view="Access", candidate=None, *, roads=True, show_schools=True):
    fig = go.Figure()
    area = study.boundary.simplify(85)
    xmin, ymin, xmax, ymax = np.array(area.bounds)/1000
    outline(fig, area, "#FCFBF5", "#547F78", 1.4)
    if view == "Density":
        for cell in study.grid.itertuples():
            rate = cell.schools_per_100_km2
            shade = ("#F5EED8" if not cell.schools else "#AFDACC" if rate < 1 else
                     "#55AC98" if rate < 3 else "#11615B")
            tip = f"Cell {cell.cell} · {cell.schools} mapped schools<br>{cell.km2:.1f} km² · {rate:.1f} per 100 km²"
            outline(fig, cell.geometry.simplify(70), shade, "#FFFFFF", .6, tip)
    if roads:
        tracks = [np.vstack([np.asarray(line.coords)/1000, [np.nan, np.nan]])
                  for shape in study.roads.geometry for line in parts(shape.simplify(120), "LineString")]
        if tracks:
            coords = np.concatenate(tracks)
            fig.add_trace(go.Scatter(x=coords[:, 0], y=coords[:, 1], mode="lines", hoverinfo="skip",
                                     line=dict(color="#A7B6B0",width=1.2), showlegend=False))
    rows = scenario(study.places, radius, candidate)
    if view == "Access":
        categories = [(rows.in_range, "Within", TEAL), (~rows.after_within, "Beyond", GOLD),
                      (rows.newly_within, "Gain", PURPLE)]
        for mask, label, colour in categories:
            frame = rows.loc[mask]
            hints = [f"{escape(p.name)} · {p.kind}<br>School {p.school_km:.2f} km · Road {p.road_km:.2f} km"
                     + (f"<br>Scenario {p.after_km:.2f} km" if candidate else "")
                     for p in frame.itertuples()]
            points(fig, frame, label, colour, 7 if label == "Gain" else 5.7, hints)
    if show_schools:
        schools = study.schools
        colours = np.where(schools.cluster < 0, "#A66009", TEAL) if view=="Clusters" else INK
        tips = [f"{escape(x.name)}<br>OSM {x.osm}" + ("<br>Outside clusters" if x.cluster < 0
                else f"<br>Cluster {x.cluster + 1}") for x in schools.itertuples()]
        points(fig, schools, "School", colours, 7 if view=="Clusters" else 5, tips, "diamond")
    if candidate is not None:
        site = rows[rows.osm.eq(candidate)]
        cx, cy = site.iloc[0][["x_km","y_km"]]
        fig.add_shape(type="circle",x0=cx-radius,x1=cx+radius,y0=cy-radius,y1=cy+radius,
                      fillcolor="rgba(114,83,185,.14)", line=dict(width=2,color=PURPLE))
        points(fig, site, "Proposed", PURPLE, 15, ["Hypothetical school"], "star")
    cities = rows.loc[rows.kind.eq("city")].head(3)
    for p in cities.itertuples():
        fig.add_annotation(x=p.x_km, y=p.y_km, text=escape(p.name), showarrow=False,
                           yshift=16, bgcolor="rgba(255,255,255,.92)", font=dict(size=12,color=INK))
    fig.add_annotation(x=.04, y=.98, xref="paper", yref="paper", showarrow=False,
                       text="▲<br>N",font=dict(size=12,color=INK))
    fig.add_shape(type="line",x0=xmin,x1=xmin+20,y0=ymin-6,y1=ymin-6,line=dict(width=3,color=INK))
    fig.add_annotation(x=xmin+10,y=ymin-6, yshift=10,text="20 km",showarrow=False,font=dict(size=10,color=INK))
    fig.update_layout(height=496, margin=dict(t=0,b=0,l=0,r=0), showlegend=False, dragmode="pan",
                      plot_bgcolor=PAPER,paper_bgcolor=PAPER,hoverlabel=dict(bgcolor=INK,font_color="white"),
                      xaxis=dict(visible=False, range=[xmin-10,xmax+10]),
                      yaxis=dict(visible=False, range=[ymin-10,ymax+10],scaleanchor="x",scaleratio=1))
    return fig


def deck(study, radius=5):
    """An interactive geographic view without third-party base tiles."""
    rows = scenario(study.places, radius)
    border = gpd.GeoSeries([study.boundary.simplify(90)],crs=CRS).to_crs(4326)
    xmin,ymin,xmax,ymax = border.total_bounds
    zoom = math.log2(min(440*360/(512*(xmax-xmin)), 405*345/(512*(ymax-ymin))))
    layers = [pdk.Layer("GeoJsonLayer", border.__geo_interface__, filled=True, stroked=True,
                        get_fill_color=[228,239,231],get_line_color=[59,106,95],line_width_min_pixels=1)]
    for frame, label, colour, size in [
        (rows[rows.in_range], "Within radius", [9,116,106], 3),
        (rows[~rows.in_range], "Beyond radius", [184,105,9], 3),
        (study.schools, "School", [18,50,54], 5)]:
        data = [{"position":[r.longitude,r.latitude], "label":label,"caption":escape(r.name)}
                for r in frame.itertuples()]
        layers.append(pdk.Layer("ScatterplotLayer", data, get_position="position", get_fill_color=colour,
                                stroked=True, get_line_color=[255,255,255], line_width_min_pixels=.7,
                                radius_min_pixels=size, pickable=True))
    return pdk.Deck(layers=layers, map_style=None, map_provider=None, tooltip={"text":"{caption} · {label}"},
                    initial_view_state=pdk.ViewState(latitude=(ymin+ymax)/2,longitude=(xmin+xmax)/2,zoom=zoom))
