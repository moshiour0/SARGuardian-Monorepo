#!/usr/bin/env python3
"""Stable-ground control-area selection for the SARGuardian flagging policy.

A control area must be independently stable, comparable to the study AOI,
and separate from the moving area (flagging policy v1.0, section 5).
This module implements the selection from stored terrain data; it does not
decide the control areas. The proposed polygons it emits are PROPOSED:
the owner must approve the exact polygons before any control run.

Method (all inputs are real stored data, never invented):
  * Terrain grid: the stored Langtang sensitivity grid (lat/lon/elev/slope/
    aspect per cell) from the 006d4cd source snapshot.
  * Moving-area exclusions: DETACHMENT-like scar candidates from the stored
    scar list, buffered by ``scar_buffer_m``; and the river corridor traced
    through the stored dam-site points (nearest-neighbour chained into
    polylines, broken where the gap exceeds 6 km), buffered by
    ``river_buffer_m``.
  * Comparability: candidate cells must lie inside the AOI and have slope
    inside the grid's interquartile range, so the control is neither
    artificially flat nor steeper than the study terrain.
  * Polygons are the union of qualifying grid cells (8-connected clusters),
    extracted with rasterio.features.shapes on the exact grid, so the
    boundary is the data, not a hand drawing.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.transform import Affine

# The Langtang, Gosaikunda-04 job AOI (displacement job
# 3cb81f99-f23c-434f-973d-3706a56ff776, 2026-06-20 to 2026-08-23).
LANGTANG_AOI_WKT = (
    "POLYGON((85.389754 28.359011, 85.20436 28.188479, 85.402114 28.081909,"
    " 85.731704 28.189689, 85.690505 28.296152, 85.389754 28.359011))"
)

EARTH_RADIUS_M = 6_371_000.0


def parse_wkt_ring(aoi_wkt: str) -> list[tuple[float, float]]:
    """Parse a single-ring POLYGON WKT into (lon, lat) pairs."""
    text = aoi_wkt.strip()
    if not text.upper().startswith("POLYGON((") or not text.endswith("))"):
        raise ValueError("AOI_WKT_MUST_BE_A_SINGLE_RING_POLYGON")
    ring: list[tuple[float, float]] = []
    for item in text[len("POLYGON(("):-2].split(","):
        parts = item.split()
        if len(parts) != 2:
            raise ValueError("AOI_WKT_COORDINATE_MALFORMED")
        lon, lat = float(parts[0]), float(parts[1])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("AOI_WKT_COORDINATE_OUTSIDE_WGS84")
        ring.append((lon, lat))
    if len(ring) < 4 or ring[0] != ring[-1]:
        raise ValueError("AOI_WKT_RING_MUST_BE_CLOSED")
    return ring


def point_in_ring(lon: float, lat: float, ring: list[tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon test for a single ring."""
    inside = False
    count = len(ring)
    j = count - 1
    for i in range(count):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / (yj - yi) + xi
        ):
            inside = not inside
        j = i
    return inside


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def _segment_distance_m(
    lat: float, lon: float,
    lat1: float, lon1: float, lat2: float, lon2: float,
) -> float:
    """Distance from a point to a segment, equirectangular approximation."""
    x = math.radians(lon - lon1) * math.cos(math.radians(lat1))
    y = math.radians(lat - lat1)
    x2 = math.radians(lon2 - lon1) * math.cos(math.radians(lat1))
    y2 = math.radians(lat2 - lat1)
    length2 = x2 * x2 + y2 * y2
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, (x * x2 + y * y2) / length2))
    return math.hypot(x - t * x2, y - t * y2) * EARTH_RADIUS_M


def order_polylines(
    points: list[tuple[float, float]], *, max_gap_m: float = 6000.0
) -> list[list[tuple[float, float]]]:
    """Chain unordered points into corridor polylines by nearest neighbour.

    The stored dam sites are not ordered along the river, so file order
    must not be trusted as the river path. Nearest-neighbour chaining
    approximates each corridor, but a step longer than ``max_gap_m`` breaks
    the corridor instead of inventing a segment across unrelated ground:
    the sites may sit on different branches, and a long jump would exclude
    cells along a line no river follows. Each returned polyline is one
    continuous corridor; the result is an exclusion corridor, not a
    surveyed river line, and is labelled as such.
    """
    if len(points) < 2:
        return [list(points)] if points else []
    remaining = list(points)
    start = min(remaining, key=lambda p: (p[0], p[1]))
    remaining.remove(start)
    polylines: list[list[tuple[float, float]]] = [[start]]
    while remaining:
        last = polylines[-1][-1]
        nxt = min(
            remaining,
            key=lambda p: haversine_m(last[1], last[0], p[1], p[0]),
        )
        remaining.remove(nxt)
        if haversine_m(last[1], last[0], nxt[1], nxt[0]) > max_gap_m:
            polylines.append([nxt])
        else:
            polylines[-1].append(nxt)
    return polylines


def distance_to_polylines_m(
    lat: float, lon: float, polylines: list[list[tuple[float, float]]]
) -> float:
    """Shortest distance from a point to any polyline in a list."""
    best = float("inf")
    for polyline in polylines:
        if not polyline:
            continue
        if len(polyline) == 1:
            best = min(best, haversine_m(lat, lon, polyline[0][1], polyline[0][0]))
            continue
        best = min(
            best,
            min(haversine_m(lat, lon, plat, plon) for plon, plat in polyline),
        )
        for (lon1, lat1), (lon2, lat2) in zip(polyline, polyline[1:]):
            best = min(best, _segment_distance_m(lat, lon, lat1, lon1, lat2, lon2))
    return best


def _scar_exclusion_m(scar: dict[str, Any], scar_buffer_m: float) -> float:
    """Exclusion distance from a scar centroid: the buffer beyond the scar edge.

    The stored scar area gives an equivalent radius (area treated as a
    disc); the buffer is measured from that edge, not from the centroid,
    so a large scar does not leave its own margin inside the buffer.
    """
    try:
        area_km2 = float(scar.get("area_km2") or 0.0)
    except (TypeError, ValueError):
        area_km2 = 0.0
    radius_m = math.sqrt(max(area_km2, 0.0) / math.pi) * 1000.0
    return scar_buffer_m + radius_m


def _grid_indices(values: list[float]) -> dict[float, int]:
    ordered = sorted(set(values))
    return {round(v, 5): i for i, v in enumerate(ordered)}
    ordered = sorted(set(values))
    return {round(v, 5): i for i, v in enumerate(ordered)}


def _cluster_cells(cells: set[tuple[int, int]]) -> list[set[tuple[int, int]]]:
    # 4-connectivity, matching rasterio.features.shapes: diagonal-only
    # contact does not make one polygon, so clusters must not rely on it.
    seen: set[tuple[int, int]] = set()
    clusters: list[set[tuple[int, int]]] = []
    for start in sorted(cells):
        if start in seen:
            continue
        stack = [start]
        component: set[tuple[int, int]] = set()
        while stack:
            cell = stack.pop()
            if cell in seen or cell not in cells:
                continue
            seen.add(cell)
            component.add(cell)
            for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbour = (cell[0] + di, cell[1] + dj)
                if neighbour in cells and neighbour not in seen:
                    stack.append(neighbour)
        clusters.append(component)
    clusters.sort(key=len, reverse=True)
    return clusters


def _cells_to_polygon(
    cluster: set[tuple[int, int]],
    lats: list[float],
    lons: list[float],
) -> dict[str, Any] | None:
    """Turn a cluster of grid cells into the union-of-cells polygon.

    Each grid point stands for a square cell of the grid spacing, centred
    on the point. The polygon is extracted with rasterio.features.shapes
    on that exact mask, so the boundary follows the data cells. Only a
    hole-free single-ring polygon is returned: a control AOI must be a
    single ring (the job AOI contract rejects holes), and a hole would
    mean non-qualifying ground inside the control. A cluster whose
    largest shape has a hole yields no polygon here; the caller moves on
    to the next cluster.
    """
    rows = [i for i, _ in cluster]
    cols = [j for _, j in cluster]
    row0, row1 = min(rows), max(rows)
    col0, col1 = min(cols), max(cols)
    step_lat = abs(lats[1] - lats[0]) if len(lats) > 1 else 0.003
    step_lon = abs(lons[1] - lons[0]) if len(lons) > 1 else 0.003
    mask = np.zeros((row1 - row0 + 1, col1 - col0 + 1), dtype=np.uint8)
    for i, j in cluster:
        mask[i - row0, j - col0] = 1
    transform = Affine(
        step_lon, 0.0, lons[col0] - step_lon / 2.0,
        0.0, -step_lat, lats[row1] + step_lat / 2.0,
    )
    # The raster rows run north to south; our row index runs south to north.
    mask = np.flipud(mask)
    best: dict[str, Any] | None = None
    best_area = -1.0
    for geom, value in shapes(mask, mask=mask, transform=transform):
        if int(value) != 1 or len(geom["coordinates"]) != 1:
            continue
        ring = geom["coordinates"][0]
        area = 0.0
        for k in range(len(ring) - 1):
            area += ring[k][0] * ring[k + 1][1] - ring[k + 1][0] * ring[k][1]
        area = abs(area) / 2.0
        if area > best_area:
            best_area = area
            best = geom
    return best


def _polygon_area_km2(geometry: dict[str, Any]) -> float:
    """Shoelace area of a WGS84 polygon, projected to its UTM zone."""
    from pyproj import Transformer

    ring = geometry["coordinates"][0]
    lons = [c[0] for c in ring]
    lats = [c[1] for c in ring]
    zone = int((sum(lons) / len(lons) + 180) / 6) + 1
    project = Transformer.from_crs("EPSG:4326", f"EPSG:326{zone:02d}", always_xy=True)
    xs, ys = project.transform(lons, lats)
    twice = 0.0
    for k in range(len(xs) - 1):
        twice += xs[k] * ys[k + 1] - xs[k + 1] * ys[k]
    return abs(twice) / 2.0 / 1e6


def ring_to_wkt(geometry: dict[str, Any]) -> str:
    ring = geometry["coordinates"][0]
    return "POLYGON((" + ", ".join(f"{lon:.6f} {lat:.6f}" for lon, lat in ring) + "))"


def propose_control_polygons(
    aoi_wkt: str,
    terrain_rows: list[dict[str, Any]],
    scar_points: list[dict[str, Any]],
    river_points: list[tuple[float, float]],
    *,
    scar_buffer_m: float = 1000.0,
    river_buffer_m: float = 500.0,
    min_cells: int = 15,
    max_polygons: int = 2,
) -> list[dict[str, Any]]:
    """Propose stable-ground control polygons from stored terrain data.

    terrain_rows carry lat, lon, elev_m, slope_deg per grid cell.
    scar_points carry lat, lon (DETACHMENT-like scar candidates).
    river_points are (lon, lat) dam-site points tracing the river corridor.
    Returns proposed polygons with their rationale; every polygon is
    PROPOSED, never approved, until the owner approves it (policy D3).
    """
    ring = parse_wkt_ring(aoi_wkt)
    river_paths = order_polylines(river_points)
    slopes = sorted(float(r["slope_deg"]) for r in terrain_rows)
    count = len(slopes)
    slope_low = slopes[count // 4]
    slope_high = slopes[3 * count // 4]
    lats = sorted({round(float(r["lat"]), 5) for r in terrain_rows})
    lons = sorted({round(float(r["lon"]), 5) for r in terrain_rows})
    lat_index = _grid_indices([float(r["lat"]) for r in terrain_rows])
    lon_index = _grid_indices([float(r["lon"]) for r in terrain_rows])
    qualifying: set[tuple[int, int]] = set()
    cell_rows: dict[tuple[int, int], dict[str, Any]] = {}
    for row in terrain_rows:
        lat, lon = float(row["lat"]), float(row["lon"])
        slope = float(row["slope_deg"])
        if not point_in_ring(lon, lat, ring):
            continue
        if not slope_low <= slope <= slope_high:
            continue
        if any(
            haversine_m(lat, lon, float(s["lat"]), float(s["lon"]))
            < _scar_exclusion_m(s, scar_buffer_m)
            for s in scar_points
        ):
            continue
        if distance_to_polylines_m(lat, lon, river_paths) < river_buffer_m:
            continue
        key = (lat_index[round(lat, 5)], lon_index[round(lon, 5)])
        qualifying.add(key)
        cell_rows[key] = row
    proposals: list[dict[str, Any]] = []
    for cluster in _cluster_cells(qualifying):
        if len(cluster) < min_cells or len(proposals) >= max_polygons:
            continue
        geometry = _cells_to_polygon(cluster, lats, lons)
        if geometry is None:
            continue
        # The polygon, not the raw cluster, defines the control: recount
        # the cells whose centres fall inside it, so the reported cells,
        # slope and elevation describe exactly the proposed ground.
        poly_ring = geometry["coordinates"][0]
        cells = [
            cell_rows[key] for key in sorted(cluster)
            if point_in_ring(
                float(cell_rows[key]["lon"]), float(cell_rows[key]["lat"]),
                [(lon, lat) for lon, lat in poly_ring],
            )
        ]
        if len(cells) < min_cells:
            continue
        nearest_scar = min(
            haversine_m(
                float(r["lat"]), float(r["lon"]),
                float(s["lat"]), float(s["lon"]),
            )
            - _scar_exclusion_m(s, 0.0)
            for r in cells for s in scar_points
        )
        proposals.append({
            "control_id": f"LANGTANG-CONTROL-{len(proposals) + 1:02d}",
            "status": "PROPOSED",
            "geometry": geometry,
            "aoi_wkt": ring_to_wkt(geometry),
            "area_km2": round(_polygon_area_km2(geometry), 3),
            "grid_cells": len(cluster),
            "mean_slope_deg": round(
                sum(float(r["slope_deg"]) for r in cells) / len(cells), 1
            ),
            "mean_elev_m": round(
                sum(float(r["elev_m"]) for r in cells) / len(cells), 0
            ),
            "nearest_scar_m": round(nearest_scar, 0),
            "slope_band_deg": [round(slope_low, 1), round(slope_high, 1)],
            "rationale": (
                "Inside the Langtang job AOI; slope inside the terrain-grid "
                "interquartile range; at least "
                f"{scar_buffer_m:.0f} m beyond the mapped edge of every "
                "DETACHMENT-like scar and "
                f"{river_buffer_m:.0f} m from the dam-site river corridor; "
                "boundary is the union of the qualifying grid cells."
            ),
        })
    return proposals


def validate_control_polygon(
    geometry: dict[str, Any],
    aoi_wkt: str,
    terrain_rows: list[dict[str, Any]],
    scar_points: list[dict[str, Any]],
    river_points: list[tuple[float, float]],
    *,
    scar_buffer_m: float = 1000.0,
    river_buffer_m: float = 500.0,
    min_area_km2: float = 1.0,
) -> list[str]:
    """Check a proposed control polygon against the policy criteria.

    Returns a list of problems; an empty list means the polygon passes
    every check this module can perform without a processing run.
    The buffer checks are applied to grid-cell centres, because the
    selection rule is defined on cells: a polygon built from qualifying
    cells must contain no non-qualifying cell centre.
    """
    problems: list[str] = []
    ring = geometry.get("coordinates", [[]])[0] if geometry.get("type") == "Polygon" else []
    if len(geometry.get("coordinates", [])) != 1:
        problems.append("CONTROL_MUST_BE_A_SINGLE_RING_POLYGON")
        return problems
    if len(ring) < 4 or ring[0] != ring[-1]:
        problems.append("CONTROL_RING_MUST_BE_CLOSED")
        return problems
    aoi_ring = parse_wkt_ring(aoi_wkt)
    if not all(point_in_ring(lon, lat, aoi_ring) for lon, lat in ring):
        problems.append("CONTROL_NOT_FULLY_INSIDE_AOI")
    centroid_lon = sum(c[0] for c in ring[:-1]) / (len(ring) - 1)
    centroid_lat = sum(c[1] for c in ring[:-1]) / (len(ring) - 1)
    if not point_in_ring(centroid_lon, centroid_lat, aoi_ring):
        problems.append("CONTROL_CENTROID_OUTSIDE_AOI")
    area = _polygon_area_km2(geometry)
    if area < min_area_km2:
        problems.append(f"CONTROL_AREA_TOO_SMALL_KM2={area:.3f}")
    river_paths = order_polylines(river_points)
    slopes = sorted(float(r["slope_deg"]) for r in terrain_rows)
    count = len(slopes)
    slope_low, slope_high = slopes[count // 4], slopes[3 * count // 4]
    inside_cells = 0
    for row in terrain_rows:
        lat, lon = float(row["lat"]), float(row["lon"])
        if not point_in_ring(lon, lat, ring):
            continue
        inside_cells += 1
        slope = float(row["slope_deg"])
        if not point_in_ring(lon, lat, aoi_ring):
            problems.append("CONTROL_CONTAINS_CELL_OUTSIDE_AOI")
            break
        if not slope_low <= slope <= slope_high:
            problems.append("CONTROL_CONTAINS_CELL_OUTSIDE_SLOPE_BAND")
            break
        if any(
            haversine_m(lat, lon, float(s["lat"]), float(s["lon"]))
            < _scar_exclusion_m(s, scar_buffer_m)
            for s in scar_points
        ):
            problems.append("CONTROL_CONTAINS_CELL_INSIDE_SCAR_BUFFER")
            break
        if distance_to_polylines_m(lat, lon, river_paths) < river_buffer_m:
            problems.append("CONTROL_CONTAINS_CELL_INSIDE_RIVER_BUFFER")
            break
    if inside_cells == 0:
        problems.append("CONTROL_CONTAINS_NO_TERRAIN_CELL")
    return problems


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def load_stored_inputs(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[tuple[float, float]]]:
    """Load the stored 006d4cd snapshot inputs for the Langtang control."""
    outputs = (
        root / "migration" / "source-snapshots" / "nisar-pins" / "006d4cd" / "outputs"
    )
    with (outputs / "sensitivity_langtang.csv").open(newline="", encoding="utf-8") as fh:
        terrain = [dict(row) for row in csv.DictReader(fh)]
    with (outputs / "scar_candidates_source.csv").open(newline="", encoding="utf-8") as fh:
        scars = [
            dict(row) for row in csv.DictReader(fh)
            if "DETACHMENT" in str(row.get("reading") or "")
        ]
    dams = json.loads((outputs / "dam_sites_langtang.geojson").read_text(encoding="utf-8"))
    river = [
        (float(f["geometry"]["coordinates"][0]), float(f["geometry"]["coordinates"][1]))
        for f in dams.get("features", [])
        if f.get("geometry", {}).get("type") == "Point"
    ]
    return terrain, scars, river


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aoi-wkt", default=LANGTANG_AOI_WKT)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scar-buffer-m", type=float, default=1000.0)
    parser.add_argument("--river-buffer-m", type=float, default=500.0)
    parser.add_argument("--min-cells", type=int, default=15)
    parser.add_argument("--max-polygons", type=int, default=2)
    args = parser.parse_args()
    root = _repo_root()
    terrain, scars, river = load_stored_inputs(root)
    proposals = propose_control_polygons(
        args.aoi_wkt, terrain, scars, river,
        scar_buffer_m=args.scar_buffer_m,
        river_buffer_m=args.river_buffer_m,
        min_cells=args.min_cells,
        max_polygons=args.max_polygons,
    )
    for proposal in proposals:
        problems = validate_control_polygon(
            proposal["geometry"], args.aoi_wkt, terrain, scars, river,
            scar_buffer_m=args.scar_buffer_m,
            river_buffer_m=args.river_buffer_m,
        )
        proposal["validation_problems"] = problems
        print(f"{proposal['control_id']}: {proposal['grid_cells']} cells, "
              f"{proposal['area_km2']} km2, validation={problems or 'PASS'}")
    feature_collection = {
        "type": "FeatureCollection",
        "properties": {
            "schema_version": "sarguardian-stable-ground-control-proposal/1.0",
            "status": "PROPOSED",
            "aoi": "Langtang, Gosaikunda-04 (job 3cb81f99-f23c-434f-973d-3706a56ff776)",
            "dates": "2026-06-20 to 2026-08-23",
            "science_revision": "006d4cd",
            "method": (
                "Qualifying terrain-grid cells: inside the AOI, slope inside "
                "the grid interquartile range, at least the scar buffer from "
                "every DETACHMENT-like scar, at least the river buffer from "
                "the dam-site river corridor. Polygons are unions of "
                "qualifying grid cells (8-connected clusters)."
            ),
            "note": "PROPOSED, not approved. The owner must approve the exact "
                    "polygons before any control run (flagging policy v1.0, D3).",
        },
        "features": [
            {
                "type": "Feature",
                "properties": {k: v for k, v in p.items() if k != "geometry"},
                "geometry": p["geometry"],
            }
            for p in proposals
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(feature_collection, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"WROTE {args.out} features={len(proposals)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
