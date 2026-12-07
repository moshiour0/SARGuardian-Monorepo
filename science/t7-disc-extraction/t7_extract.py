#!/usr/bin/env python3
"""T-7 full Sentinel-1 rock-disc extraction — NEW interferometric script.

Reads HyP3 INSAR_GAMMA products (10x2 looks, 40 m posting) for the 11
pre-registered pairs and extracts LOS displacement over the pre-registered
500 m rock disc plus 120 matched control discs per track, scored against the
pre-registered thresholds. Written 2026-12-06 by Moshiour Rahman Sarker.

WHY A NEW SCRIPT: Sah's staged code (~/workspace/sarguardian-work/sah-zenodo/,
Langtang v7.0.0) is AMPLITUDE OFFSET TRACKING (s1_ot_floor.py measures
amplitude offsets in metres). It has no phase, no coherence and no cumulative
LOS, so it CANNOT run on HyP3 phase products. This script is the new
interferometric extraction. Sah's code stays the reference only for disc
geometry, the control design, and the offset-tracking floor cross-check.

PRE-REGISTRATION (sources: prove-mechanism/track3-s1-icimod.md §4.5,
prove-mechanism/tests-2day/t-7-rock-motion-recovery.md §1.1/§1.5,
prove-mechanism-research-2026-12-06.md Track 3):
  disc: circle, centre 85.5200 E, 28.2780 N, radius 500 m; 0% RGI ice;
        mean slope 49.0 deg, elevation 4957 m, downslope aspect 320 deg
        (NW) — see R13: Track 3 printed 220 deg, which is wrong (two
        sign errors in its aspect code); the disc LOCATION is unchanged.
  floor: 13 mm/month LOS = 5.1 mm LOS per 12-day pair = 0.43 mm/day LOS.
  ceiling: 13.8 mm LOS per pair (half-fringe, lambda/4) = 1.15 mm/day LOS.
  verdict (track3 §4.5): cumulative LOS above the floor AND above the 95th
        percentile of the 120 matched controls on BOTH tracks -> part (b)
        SUPPORTED at S1 sensitivity; within controls / below floor ->
        UNPROVEN, not disproven (report the bound).
  usable fraction on descending < ~30% -> test under-powered on that track.
  ICIMOD-implied rate ~8.3 mm/day LOS (~100 mm/pair, 7x ceiling) in coherent
        unwrapped phase -> falsifies Sah's ceiling analysis (needs both
        tracks + NISAR + optical before belief); same rate seen only as
        decorrelation -> consistent with fast motion but unquantified.

PRODUCT FACTS (HyP3 INSAR_GAMMA product guide):
  _los_disp.tif : LOS displacement, METRES, + = TOWARDS the sensor.
  _unw_phase.tif: unwrapped phase, RADIANS, + = AWAY from the sensor.
        LOS = -phase * lambda / (4*pi), lambda = 0.055465763 m.
        The two have OPPOSITE sign conventions — never mix them up.
  _corr.tif     : coherence, 0-1. _amp.tif: sigma0 power (linear).
  _inc_map.tif  : LOCAL incidence angle (terrain-aware), RADIANS.
  Nodata is read from each GeoTIFF's own tag; 0 is a legitimate value.
  No look-vector or DEM file is in the products (not requested).
  Each product's phase is relative to its own highest-coherence pixel
  (set to 0), so every pair is RE-REFERENCED to stable ground (below).

AMBIGUITIES IN THE PRE-REGISTRATION AND THE RESOLUTIONS ADOPTED HERE
(R1-R12). These are decisions, stated explicitly; they do not silently
change the test. The verdict rule itself (floor + 95th percentile of
controls, both tracks) is unchanged.
  R1  120-control design underspecified (no tolerances, domain, separation,
      ice rule or seed; Sah 2026b code not on disk). RESOLUTION: controls
      are re-implemented HERE with the tolerances CHOSEN in R14 (slope
      +-10 deg, aspect +-60 deg, elevation +-500 m, local incidence
      +-5 deg — the loosest values still recognisable as the disc's
      terrain class; the tighter values originally planned here, slope
      +-5 / aspect +-30 / elev +-300, were measured on the real DEM and
      yield only 3-5 controls), ice-free (0 RGI cells in the disc),
      >=1000 m from the disc centre, >=1000 m from other control centres
      (relaxed to 750 m then 500 m only if <120 are found, and logged),
      >=1000 m from the Meena detachment point, inside the track's
      product footprint. Fixed seed 20260826. The control list is
      written to a file and FROZEN before any displacement is read; the
      extract step refuses to run without that file. This is a
      re-implementation, not Sah's literal 120.
  R2  "BOTH descending tracks" but only one descending track (rel. orbit
      19) exists in the products. RESOLUTION: "both tracks" = descending
      19 AND ascending 85, the two tracks we have. The verdict requires
      the condition on both.
  R3  Window mismatch (7 Jul-24 Aug 2026 ICIMOD window vs 25 Jun-5 Sep).
      RESOLUTION: PRIMARY cumulative window = pairs whose intervals lie
      inside [2026-07-07, 2026-08-24]: descending 4 pairs (7 Jul-24 Aug,
      48 d), ascending 3 pairs (11 Jul-16 Aug, 36 d) — the asymmetry is
      real (the next ascending pair is event-spanning) and is reported.
      SECONDARY cumulative = all pre-collapse pairs per track.
      Scoring is on the RATE (cumulative / window days, mm/month), so
      the two windows are comparable against the 13 mm/month floor.
  R4  "Cumulative displacement" has no stated estimator. RESOLUTION:
      cumulative LOS per track = SUM of the per-pair disc-median relative
      LOS values over the consecutive window pairs. Reference per pair =
      median of the 120 control disc-medians in that pair (stable-ground
      zero); disc relative LOS = disc median - reference. This removes
      the per-product arbitrary reference point and common-mode
      atmosphere to first order.
  R5  Floor applied per pair vs cumulatively. RESOLUTION: BOTH are
      scored and reported: per-pair relative LOS vs 5.1 mm/pair (count
      of pairs above floor, as in the partial test) AND cumulative rate
      vs 13 mm/month. The verdict uses the cumulative.
  R6  OT-only quantities in the "Sah-method" description. RESOLUTION:
      the three phase-test quantities are computed from HyP3 products:
      amplitude percentile (from _amp.tif), coherence ranking (from
      _corr.tif), cumulative LOS (from _los_disp.tif, cross-checked
      against _unw_phase.tif). The OT rules (32 px patches, 2-sigma32)
      do NOT apply.
  R7  Floor in horizontal-plane vs LOS units. RESOLUTION: the verdict is
      scored in LOS units directly. The partial test's ~165 mm/day
      horizontal floor does NOT carry over (different product, different
      quantity); the new LOS bound supersedes it for LOS.
  R8  Usable mask undefined for the rock disc. RESOLUTION: a pixel is
      usable iff _los_disp.tif AND _corr.tif AND _inc_map.tif are finite
      (not nodata) AND local incidence <= 70 deg. No shadow layer ships
      in the products, so shadow is NOT masked (stated limitation).
      Usable fraction is reported per pair and intersected across the
      window pairs, per track.
  R9  "Coherent direction" invoked but undefined; LOS is a scalar (no
      azimuth). RESOLUTION: the direction test is replaced by two stated
      checks: (i) SIGN CONSISTENCY — at least 2/3 of the window pairs
      in a track share the sign of the cumulative LOS; (ii) EXPECTED
      SIGN — the cumulative LOS sign must match the sign predicted for
      pure downslope motion (aspect 320 deg, slope 49 deg — see R13)
      from the LOS unit vector of that track (nominal S1 headings
      347.1 deg ascending / 192.9 deg descending, median local incidence
      from _inc_map.tif).
      A single-pair excursion never counts — the verdict is cumulative.
  R10 Source-history and fake-event controls named but unspecified.
      RESOLUTION: fake-event = the same cumulative machinery run on
      pairs ending on/before a fake-event date (descending 31 Jul 2026,
      ascending 4 Aug 2026); it must come out NULL. Source-history =
      the per-pair disc values of the first two pairs per track,
      reported as the baseline; no pass/fail.
  R11 Half-fringe ceiling: Langtang 13.8 mm LOS/pair vs Budhi 18/30 mm
      downslope. RESOLUTION: the ICIMOD-rate falsification check uses
      the LOS ceiling 13.8 mm/pair (the ICIMOD rate is stated in LOS:
      ~8.3 mm/day = ~100 mm/pair).
  R12 Disc aspect reference: use 320 deg (rock disc, true downslope),
      NOT Sah's 280.5 deg and NOT Track 3's printed 220 deg (see R13).
  R13 CORRECTION — the disc's downslope aspect is 320 deg (NW), not the
      220 deg (SW) printed in Track 3. Evidence (recomputed 2026-12-06
      from the same Copernicus GLO-30 DEM): Track 3's per-pixel formula
      arctan2(gz_x, -gz_y) yields the UPSLOPE azimuth (its np.gradient
      axis 0 increases southward on a north-up raster, so gz_y is
      -dz/dnorth, and -gz_y is dz/dnorth); its circular mean then
      NEGATES the direction. Re-running its exact code gives upslope
      circmean 140.1 deg, negated 219.9 deg (= the published 220), while
      the true downslope circmean is 320.1 deg (native grid) / 319.5 deg
      (UTM grid); explicit E/N finite differences at the disc centre
      give 320.3 deg. The disc LOCATION, slope (49 deg) and elevation
      (4957 m native / 4886 m UTM-30 m — a 71 m discretisation
      difference, inside the +-300 m matching tolerance) are unchanged.
      Consequence: control matching targets TRUE aspect 320 deg; the
      expected downslope LOS sign for the executed run is track-specific:
      +1 descending (median local incidence 66.5 deg, sensitivity 0.29)
      and -1 ascending (median local incidence 40.6 deg, sensitivity
      0.72), where +1 means towards the satellite. The ~0.19 / ~0.74
      sensitivities at 35 deg incidence are incidence-dependent and do
      not describe the executed run. The
      round-17 paper text stating aspect 220 deg (SW) needs this
      correction in round 18.
  R14 CORRECTION — the 120-disc null cannot reach 120. Measured on the
      real DEM (smoke test, terrain only, no displacement read): with
      the tightest defensible tolerances (slope +-5 deg, aspect +-30
      deg, elev +-300 m, LIA +-5 deg) only 31 candidate centres survive
      in a 50 km radius and 3-5 controls are accepted; even the loosest
      defensible tolerances (slope +-10, aspect +-60, elev +-500) yield
      only 246 survivors in ~20 distinct patches, i.e. ~20 controls.
      The matching terrain class is genuinely scarce, and the survivors
      are clustered, so separation is not the binding constraint.
      RESOLUTION: the extraction ALSO computes the pre-registered
      Budhi-style random-steep-patch null (220-300 patches of 7x7 px
      per pair, seed 7, ring-referenced, coherence gate 0.3), which the
      §4.5 verdict rule already names as an accepted alternative
      ("p < 0.05 vs 220-300 random patches, replicated on two tracks").
      The matched-disc null is still computed and reported at whatever n
      is achieved; the patch null is the operative verdict path when the
      disc null is under-powered (n < 30). Neither null is chosen after
      looking at results: both are computed for every pair, always.
      CHOSEN matching tolerances (terrain grounds, before any displacement
      was read): slope +-10 deg, aspect +-60 deg, elev +-500 m, LIA +-5
      deg — the loosest values still recognisable as the disc's terrain
      class (steep high NW rock); they yield ~20 controls.
      ADDENDUM (patch-null gate): the pre-registered patch rule is only
      "p < 0.05 vs 220-300 random patches" (= above the 95th percentile
      of |patch cumulatives|). The patch verdict implemented here ALSO
      requires |robust z| > 2 (disc cumulative vs the patch cumulative
      distribution, MAD sigma). Rationale: the p95 alone can be passed
      by a small absolute margin when the patch null is tight; the z
      gate requires the disc to be a genuine outlier of the null, not
      merely past its 95th percentile. Both components (p95 comparison
      AND z) are reported separately in the output, so a reader can see
      which gate decided. This gate is STRICTER than the pre-registration
      (it can only turn a SUPPORTED into UNPROVEN, never the reverse).
  R15 Patch centres are drawn ONCE per track (seed 7) and reused for all
      pairs of that track, so the cumulative patch null is defined over
      the same patches. (Budhi redraws per pair; a fixed set is required
      here because the verdict scores a CUMULATIVE over pairs.)

TRACK SEPARATION (hard rule): descending and ascending are NEVER averaged
and no single velocity is quoted without its track. All statistics, poolings
and verdicts are computed per track and reported per track.

USAGE (run from the terrain-c009 venv: ~/workspace/sarguardian-work/
terrain-c009/.venv/bin/python):
  verify-products --manifest manifest/t7-hyp3-manifest.json
                  --products-dir products/
      Checks every product zip's size and sha256 against the manifest.
  gen-controls --track descending --ref-zip products/<first-desc-zip>
               --dem <GLO-30 tiles...> --rgi <RGI shapefile>
               --out controls_descending.json
      Writes the frozen 120-control list for one track. Reads ONLY the
      incidence map from the reference product (geometry, not results).
      Refuses to overwrite an existing file unless --force is given.
  extract --products-dir products/ --manifest manifest/t7-hyp3-manifest.json
          --controls-desc controls_descending.json
          --controls-asc controls_ascending.json
          --out-dir t7-results/
      Writes t7_results.json and t7_summary.md. Never reads a result
      before the controls files exist.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import zipfile
from datetime import date

import numpy as np

# ---------------------------------------------------------------- constants

DISC_LON = 85.5200
DISC_LAT = 28.2780
DISC_R_M = 500.0
DISC_SLOPE_DEG = 49.0
# TRUE downslope aspect, 320 deg (NW). Track 3 reported 220 deg (SW), but
# that value is the product of two sign errors in track3-rock-disc-siting.py:
# (a) np.gradient axis 0 increases SOUTHWARD on a north-up raster, so
# arctan2(gz_x, -gz_y) yields the UPSLOPE azimuth, not downslope;
# (b) disc_stats negates the circular mean. Recomputed from the same DEM:
# upslope circmean 140.1 deg, negated 219.9 deg (= the published 220),
# true downslope circmean 320.1 deg (native grid) / 319.5 deg (UTM grid).
# See R13 in the module docstring. The disc LOCATION is unchanged; only
# the reported aspect and the matching target are corrected.
DISC_ASPECT_DEG = 320.0
DISC_ELEV_M = 4957.0
MEENA_LON = 85.52985
MEENA_LAT = 28.29041

LAMBDA_M = 0.055465763          # Sentinel-1 C-band wavelength, m
FLOOR_MM_PER_MONTH = 13.0       # Sah 2026b bound
FLOOR_MM_PER_PAIR = 5.1         # 13 mm/month over a 12-day pair
CEILING_MM_PER_PAIR = 13.8      # half-fringe, lambda/4
LIA_MAX_DEG = 70.0              # usable-mask incidence cap (Sah's rule)
CONTROL_N = 120
CONTROL_SEED = 20260826
MATCH_SLOPE_TOL_DEG = 10.0        # R14: tightest tolerances measured and
MATCH_ASPECT_TOL_DEG = 60.0       # rejected on terrain grounds (yield 3-5
MATCH_ELEV_TOL_M = 500.0          # controls); these loosest defensible values
MATCH_LIA_TOL_DEG = 5.0           # yield ~20. LIA stays tight (+-5 deg).
CONTROL_SEP_M = 1000.0
CONTROL_SEP_RELAX_M = (750.0, 500.0)
CONTROL_EXCL_MEENA_M = 1000.0
SEARCH_RADIUS_M = 50000.0
CONTROL_MIN_N = 30
CANDIDATE_GRID_M = 100.0

# Budhi-style random steep patches (second, independent null — see R14).
# Pre-registered in Track 3 §4.3 ("220-300 random steep patches per pair,
# Budhi design") and in the §4.5 verdict rule ("p < 0.05 vs 220-300 random
# patches, replicated on two tracks"). Patch = 7x7 px window at 40 m
# posting (Budhi bmove.py); ring = annulus around the patch.
PATCH_N = 300
PATCH_SEED = 7                     # Budhi bmove.py seed
PATCH_SIZE_PX = 7
PATCH_GRID_M = 200.0
PATCH_SLOPE_MIN_DEG = 40.0
PATCH_ELEV_TOL_M = 500.0           # DISC_ELEV_M +/- 500
PATCH_RING_IN_M = 340.0            # ~5 px beyond the patch edge (Budhi
PATCH_RING_OUT_M = 940.0           #  dilation 5..20 px at 40 m posting)
PATCH_RING_SLOPE_MIN_DEG = 35.0
DISC_RING_IN_M = 700.0             # disc radius 500 m + 200 m
DISC_RING_OUT_M = 1300.0           # disc radius 500 m + 800 m
PATCH_MIN_USABLE_PX = 10
PATCH_CORR_GATE = 0.3              # Budhi coherence gate

HEADING_ASC_DEG = 347.1         # nominal Sentinel-1 headings
HEADING_DESC_DEG = 192.9
DAYS_PER_MONTH = 30.44

PRIMARY_START = date(2026, 7, 7)
PRIMARY_END = date(2026, 8, 24)
FAKE_EVENT_DESC = date(2026, 7, 31)
FAKE_EVENT_ASC = date(2026, 8, 4)

ICIMOD_RATE_MM_PER_DAY = 8.3    # ~100 mm/pair, 7x the ceiling
ICIMOD_PAIR_MM = 100.0
USABLE_FRAC_MIN = 0.30
SIGN_CONSISTENCY_MIN = 2.0 / 3.0
COHERENCE_GATE = 0.3             # Budhi convention, diagnostic only

BAND_SUFFIXES = {
    "los": "_los_disp.tif",
    "unw": "_unw_phase.tif",
    "corr": "_corr.tif",
    "amp": "_amp.tif",
    "inc": "_inc_map.tif",
}
UTM_CRS = "EPSG:32645"          # WGS 84 / UTM zone 45N
DEM_RES_M = 30.0

# ---------------------------------------------------------------- helpers


def circ_deg(a: float, b: float) -> float:
    """Smallest absolute angular distance between two azimuths, degrees."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def median_mad(values: np.ndarray):
    """Median and MAD-based sigma (x1.4826) of a finite array."""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return float("nan"), float("nan"), 0
    med = float(np.median(v))
    mad = float(np.median(np.abs(v - med))) * 1.4826
    return med, mad, int(v.size)


def percentile_of(value: float, dist) -> float:
    """Percentile of value within dist (0-100), linear interpolation."""
    d = np.asarray(dist, dtype=float)
    d = d[np.isfinite(d)]
    if d.size == 0 or not np.isfinite(value):
        return float("nan")
    return float(np.mean(d <= value) * 100.0)


def los_from_phase_mm(phase_rad: np.ndarray) -> np.ndarray:
    """Unwrapped phase (rad, + = away) -> LOS displacement (mm, + = towards).

    LOS = -phase * lambda / (4*pi). The minus sign is the documented
    opposite sign convention between _unw_phase.tif and _los_disp.tif.
    """
    return -np.asarray(phase_rad, dtype=float) * LAMBDA_M / (4.0 * math.pi) * 1000.0


def los_unit_vector(heading_deg: float, incidence_rad: float):
    """Unit vector (E, N, U) from ground toward the satellite.

    Right-looking SAR: look azimuth = heading + 90 deg.
    """
    look_deg = (heading_deg + 90.0) % 360.0
    look = math.radians(look_deg)
    inc = float(incidence_rad)
    return np.array(
        [math.sin(inc) * math.sin(look), math.sin(inc) * math.cos(look), math.cos(inc)]
    )


def downslope_unit_vector(slope_deg: float, aspect_deg: float):
    """Unit vector (E, N, U) of motion straight down the slope surface."""
    s = math.radians(slope_deg)
    a = math.radians(aspect_deg)
    return np.array([math.sin(s) * math.sin(a), math.sin(s) * math.cos(a), -math.cos(s)])


def expected_downslope_los_sign(heading_deg: float, incidence_rad: float,
                                slope_deg: float = DISC_SLOPE_DEG,
                                aspect_deg: float = DISC_ASPECT_DEG) -> int:
    """+1/-1: sign of LOS for pure downslope motion on this track (+ = towards)."""
    e = los_unit_vector(heading_deg, incidence_rad)
    d = downslope_unit_vector(slope_deg, aspect_deg)
    return 1 if float(np.dot(d, e)) >= 0 else -1


def los_sensitivity_downslope(heading_deg: float, incidence_rad: float,
                              slope_deg: float = DISC_SLOPE_DEG,
                              aspect_deg: float = DISC_ASPECT_DEG) -> float:
    """|d.e|: LOS metres per metre of downslope motion (diagnostic only)."""
    e = los_unit_vector(heading_deg, incidence_rad)
    d = downslope_unit_vector(slope_deg, aspect_deg)
    return abs(float(np.dot(d, e)))


def parse_pair_dates(job_name: str):
    """'T7-D19-20260625-20260707' -> (date(2026,6,25), date(2026,7,7))."""
    parts = job_name.split("-")
    d0 = parts[2]
    d1 = parts[3]
    return (
        date(int(d0[0:4]), int(d0[4:6]), int(d0[6:8])),
        date(int(d1[0:4]), int(d1[4:6]), int(d1[6:8])),
    )


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

# ---------------------------------------------------------------- product I/O

import rasterio
from rasterio.warp import transform as warp_transform


def find_band(zip_path: str, suffix: str) -> str:
    """Inner filename of the band ending with suffix inside the product zip."""
    with zipfile.ZipFile(zip_path) as zf:
        hits = [n for n in zf.namelist() if n.endswith(suffix)]
    if len(hits) != 1:
        raise ValueError(f"{zip_path}: expected exactly 1 file ending {suffix}, "
                         f"found {len(hits)}: {hits}")
    return hits[0]


def read_band(zip_path: str, suffix: str):
    """Read one band straight from the product zip (no unpacking).

    Returns (array float32, profile dict, nodata). Nodata is taken from the
    GeoTIFF's own tag; if the tag is absent, only non-finite values are
    invalid. 0 is a legitimate data value and is never treated as nodata.
    """
    import rasterio  # local import so helpers stay importable without it
    inner = find_band(zip_path, suffix)
    vsizip = f"/vsizip/{zip_path}/{inner}"
    with rasterio.open(vsizip) as src:
        arr = src.read(1).astype(np.float32)
        profile = dict(src.profile)
        nodata = src.nodata
    return arr, profile, nodata


def valid_mask(arr: np.ndarray, nodata) -> np.ndarray:
    """True where a pixel holds a real measurement."""
    m = np.isfinite(arr)
    if nodata is not None:
        m &= arr != nodata
    return m


def disc_window_mask(shape, transform, centre_lon: float, centre_lat: float,
                     radius_m: float, crs: str):
    """Boolean mask of pixels whose CENTRE falls inside the circle, windowed.

    Mirrors the partial test (rasterize with all_touched=False): cell-centre
    membership, not all-touched. Only the bounding-box window around the
    circle is built (never a full-raster grid). Returns (mask, (row0, col0)).
    """
    xs, ys = warp_transform("EPSG:4326", crs, [centre_lon], [centre_lat])
    cx, cy = float(xs[0]), float(ys[0])
    height, width = shape
    inv = ~transform
    c0, r0 = inv @ (cx - radius_m, cy + radius_m)
    c1, r1 = inv @ (cx + radius_m, cy - radius_m)
    col0 = max(0, int(math.floor(min(c0, c1))))
    col1 = min(width, int(math.ceil(max(c0, c1))))
    row0 = max(0, int(math.floor(min(r0, r1))))
    row1 = min(height, int(math.ceil(max(r0, r1))))
    col = np.arange(col0, col1, dtype=float) + 0.5
    row = np.arange(row0, row1, dtype=float)[:, None] + 0.5
    x = transform.c + transform.a * col + transform.b * row
    y = transform.f + transform.d * col + transform.e * row
    dist2 = (x - cx) ** 2 + (y - cy) ** 2
    return dist2 <= radius_m ** 2, (row0, col0)


def disc_stats_from_arrays(band: dict, masks: dict, disc_mask: np.ndarray):
    """Per-disc statistics from WINDOWED band arrays (see disc_window_mask).

    band: {"los": m array (metres), "unw": rad array, "corr": 0-1,
           "amp": sigma0 power, "inc": rad array}
    masks: {"los": valid bool, "corr": valid bool, "inc": valid bool}
    Returns a dict of JSON-able values (mm for LOS).
    """
    usable = masks["los"] & masks["corr"] & masks["inc"]
    inc_deg = np.degrees(band["inc"])
    usable &= inc_deg <= LIA_MAX_DEG
    n_disc = int(np.count_nonzero(disc_mask))
    n_usable = int(np.count_nonzero(disc_mask & usable))
    out = {
        "n_disc_px": n_disc,
        "n_usable_px": n_usable,
        "frac_usable": (n_usable / n_disc) if n_disc else 0.0,
    }
    if n_usable == 0:
        out.update({
            "los_med_mm": float("nan"), "los_mad_mm": float("nan"),
            "los_from_phase_med_mm": float("nan"), "phase_check_diff_mm": float("nan"),
            "corr_med": float("nan"), "amp_med": float("nan"),
            "lia_med_deg": float("nan"),
        })
        return out
    sel = disc_mask & usable
    los_mm = band["los"][sel] * 1000.0
    los_med, los_mad, _ = median_mad(los_mm)
    # phase cross-check only over pixels where _unw_phase.tif is itself
    # valid (S9: nodata inside the usable mask would otherwise bias the
    # diagnostic); if none are valid the phase median is NaN
    unw_mask = masks.get("unw")
    sel_phase = sel & unw_mask if unw_mask is not None else sel
    phase_mm = los_from_phase_mm(band["unw"][sel_phase])
    ph_med, _, _ = median_mad(phase_mm)
    corr_med, _, _ = median_mad(band["corr"][sel])
    amp_med, _, _ = median_mad(band["amp"][sel])
    lia_med, _, _ = median_mad(np.degrees(band["inc"][sel]))
    out.update({
        "los_med_mm": los_med,
        "los_mad_mm": los_mad,
        "los_from_phase_med_mm": ph_med,
        # cross-check: _los_disp.tif vs _unw_phase.tif must agree
        "phase_check_diff_mm": abs(los_med - ph_med),
        "corr_med": corr_med,
        "amp_med": amp_med,
        "lia_med_deg": lia_med,
    })
    return out


# ---------------------------------------------------------------- DEM / RGI


def build_utm_dem(dem_paths):
    """Mosaic GLO-30 tiles (EPSG:4326, 30 m) onto a UTM 45N 30 m grid.

    Returns (elev array float32, transform, crs, nodata). Tiles are adjacent
    (E084: 84-85E, E085: 85-86E) so a simple mosaic is exact.
    """
    from rasterio.merge import merge
    from rasterio.warp import reproject, Resampling
    import rasterio

    srcs = [rasterio.open(p) for p in dem_paths]
    src_nodata = srcs[0].nodata
    src_crs = srcs[0].crs  # merge() returns a plain array, not a dataset
    try:
        mosaic, mosaic_transform = merge(srcs, method="first")
    finally:
        for s in srcs:
            s.close()
    # mosaic is EPSG:4326; reproject to UTM 45N at 30 m
    from rasterio.warp import calculate_default_transform
    dst_crs = UTM_CRS
    m_h, m_w = mosaic.shape[1], mosaic.shape[2]
    left = mosaic_transform.c
    top = mosaic_transform.f
    right = left + mosaic_transform.a * m_w
    bottom = top + mosaic_transform.e * m_h
    dst_transform, dst_w, dst_h = calculate_default_transform(
        src_crs, dst_crs, m_w, m_h, left, bottom, right, top,
        resolution=DEM_RES_M)
    dst = np.full((dst_h, dst_w), np.nan, dtype=np.float32)
    reproject(
        source=mosaic[0],
        destination=dst,
        src_transform=mosaic_transform,
        src_crs=src_crs,
        dst_transform=dst_transform,
        dst_crs=dst_crs,
        resampling=Resampling.bilinear,
        src_nodata=src_nodata,
        dst_nodata=np.nan,
    )
    return dst, dst_transform, dst_crs


def slope_aspect(elev: np.ndarray, res_m: float):
    """Slope (deg) and downslope aspect (deg clockwise from north) grids.

    North-up raster convention: rows increase SOUTHWARD, columns increase
    EASTWARD, so dE/d(north) = -dE/d(row). Downslope vector (east, north)
    = (-dE/dE, -dE/dN) = (-gx, +gy) where (gy, gx) = np.gradient.
    Aspect = atan2(-gx, gy). (An earlier draft used atan2(-gx, -gy),
    which mirrors aspect north-south; verified against georeferenced
    tilted planes and against explicit E/N finite differences on the
    real DEM in the test suite.)
    """
    gy, gx = np.gradient(elev, res_m, res_m)  # gy: d/drow = -d/dN; gx: d/dE
    grad = np.hypot(gx, gy)
    slope = np.degrees(np.arctan(grad))
    aspect = (np.degrees(np.arctan2(-gx, gy))) % 360.0
    aspect = np.where(grad > 0, aspect, np.nan)
    return slope, aspect


def nan_uniform_filter(arr: np.ndarray, size: int) -> np.ndarray:
    """Box mean ignoring NaN cells (mean over valid cells only).

    Plain uniform_filter propagates a single NaN across the whole window,
    which blanked the entire control search on the voided GLO-30 DEM.
    """
    from scipy.ndimage import uniform_filter
    valid = np.isfinite(arr).astype(float)
    filled = np.where(np.isfinite(arr), arr, 0.0)
    denom = uniform_filter(valid, size=size, mode="nearest")
    out = uniform_filter(filled, size=size, mode="nearest") / np.maximum(denom, 1e-9)
    return np.where(denom > 0, out, np.nan)


def build_ice_mask_utm(dem_shape, dem_transform, dem_crs, rgi_path: str):
    """Rasterize RGI v7 polygons onto the UTM DEM grid. True = ice."""
    import shapefile
    from rasterio.features import rasterize
    from rasterio.warp import transform_geom

    reader = shapefile.Reader(rgi_path)
    shapes = reader.shapes()
    geoms = []
    for shp in shapes:
        parts = shp.parts
        pts = shp.points
        rings = []
        for i, start in enumerate(parts):
            end = parts[i + 1] if i + 1 < len(parts) else len(pts)
            ring = [(float(x), float(y)) for x, y in pts[start:end]]
            rings.append(ring)
        if len(rings) == 1:
            geoms.append({"type": "Polygon", "coordinates": [rings[0]]})
        else:
            geoms.append({"type": "Polygon",
                          "coordinates": [rings[0]] + rings[1:]})
    # RGI shapefile is EPSG:4326; transform to the DEM CRS
    geoms_utm = [transform_geom("EPSG:4326", dem_crs, g) for g in geoms]
    ice = rasterize(
        [(g, 1) for g in geoms_utm],
        out_shape=dem_shape,
        transform=dem_transform,
        fill=0,
        dtype=np.uint8,
    )
    return ice.astype(bool)


def sample_grid(grid: np.ndarray, transform, lon: float, lat: float, crs: str):
    """Nearest-cell sample of a UTM grid at a lon/lat point."""
    xs, ys = warp_transform("EPSG:4326", crs, [lon], [lat])
    inv = ~transform
    c, r = inv @ (float(xs[0]), float(ys[0]))
    ci, ri = int(round(c)), int(round(r))
    if not (0 <= ri < grid.shape[0] and 0 <= ci < grid.shape[1]):
        return float("nan")
    return float(grid[ri, ci])

# ---------------------------------------------------------------- verify-products


def find_product_zip(products_dir: str, filename: str) -> str:
    """Locate a product zip under products_dir (flat or <job>/ layout)."""
    for root, _dirs, files in os.walk(products_dir):
        if filename in files:
            return os.path.join(root, filename)
    raise FileNotFoundError(f"{filename} not found under {products_dir}")


def cmd_verify_products(manifest_path: str, products_dir: str) -> int:
    """Check every product zip's size and sha256 against the manifest."""
    with open(manifest_path) as fh:
        manifest = json.load(fh)
    ok = True
    total = 0
    print(f"{'job':32s} {'size':>14s} {'sha256':>8s}")
    for job in manifest["jobs"]:
        entry = job["files"][0]
        name, size, sha = entry["filename"], entry["size"], entry["sha256"]
        total += size
        try:
            path = find_product_zip(products_dir, name)
        except FileNotFoundError:
            print(f"{job['job_name']:32s} {'MISSING':>14s} {'--':>8s}")
            ok = False
            continue
        got_size = os.path.getsize(path)
        got_sha = sha256_file(path)
        size_ok = got_size == size
        sha_ok = got_sha == sha
        if not (size_ok and sha_ok):
            ok = False
        print(f"{job['job_name']:32s} {'OK' if size_ok else 'SIZE!':>14s} "
              f"{'OK' if sha_ok else 'SHA!':>8s}  {path}")
    print(f"total {total} bytes = {total / 1e9:.2f} GB across "
          f"{len(manifest['jobs'])} products")
    print("VERIFY " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


# ---------------------------------------------------------------- gen-controls


def _disc_window_stats(grid: np.ndarray, transform, lon: float, lat: float,
                       radius_m: float, crs: str):
    """Mean of a grid over the disc (cell-centre mask). Returns (mean, n)."""
    mask, (r0, c0) = disc_window_mask(grid.shape, transform, lon, lat,
                                      radius_m, crs)
    vals = grid[r0:r0 + mask.shape[0], c0:c0 + mask.shape[1]][mask]
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        return float("nan"), 0
    return float(np.mean(vals)), int(vals.size)


def _disc_circmean_aspect(aspect_grid: np.ndarray, transform, lon: float,
                          lat: float, radius_m: float, crs: str):
    """Circular mean aspect over the disc. Returns (aspect_deg, n)."""
    mask, (r0, c0) = disc_window_mask(aspect_grid.shape, transform, lon, lat,
                                      radius_m, crs)
    vals = aspect_grid[r0:r0 + mask.shape[0], c0:c0 + mask.shape[1]][mask]
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        return float("nan"), 0
    rad = np.radians(vals)
    m = float(np.mean(np.sin(rad)) ** 2 + np.mean(np.cos(rad)) ** 2) ** 0.5
    mean_aspect = float(np.degrees(np.arctan2(np.mean(np.sin(rad)),
                                              np.mean(np.cos(rad)))) % 360.0)
    return mean_aspect, int(vals.size)


def greedy_select(points_utm, n: int, separations):
    """Greedy acceptance with a minimum separation between accepted points.

    points_utm: list of (x, y, item) in the order to consider (already
    shuffled by the caller). Tries each separation in turn, relaxing only
    if fewer than n were accepted. Returns the accepted items.
    """
    accepted = []
    for sep in separations:
        for (x, y, item) in points_utm:
            if len(accepted) >= n:
                break
            if all(math.hypot(x - ax, y - ay) >= sep
                   for ax, ay, _ in accepted):
                accepted.append((x, y, item))
        if len(accepted) >= n:
            break
    return [item for _, _, item in accepted]


def gen_patch_centres(slope_f, elev_f, ice_f, lia_f, dem_transform, dem_crs,
                      dcx: float, dcy: float, mcx: float, mcy: float):
    """Draw the Budhi-style random steep patch centres (one fixed set).

    Candidates: 200 m grid within SEARCH_RADIUS_M of the disc, box-mean
    slope > 40 deg, box-mean elevation within +-500 m of the disc, ice-free,
    inside the incidence footprint, >=1000 m from the disc centre and from
    the Meena point. Drawn once with seed 7 (Budhi bmove.py) and reused for
    every pair of the track (R15). No separation rule (faithful to Budhi).
    Returns a list of {lon, lat, slope_deg, elev_m}.
    """
    gx = np.arange(dcx - SEARCH_RADIUS_M, dcx + SEARCH_RADIUS_M + 1,
                   PATCH_GRID_M)
    gy = np.arange(dcy - SEARCH_RADIUS_M, dcy + SEARCH_RADIUS_M + 1,
                   PATCH_GRID_M)
    GX, GY = np.meshgrid(gx, gy)
    inv = ~dem_transform
    cc, rr = inv @ (GX.ravel(), GY.ravel())
    ci = np.round(cc).astype(int)
    ri = np.round(rr).astype(int)
    inside = (ri >= 0) & (ri < elev_f.shape[0]) & (ci >= 0) \
        & (ci < elev_f.shape[1])
    keep = np.zeros(GX.size, dtype=bool)
    idx = np.where(inside)[0]
    r_idx, c_idx = ri[idx], ci[idx]
    keep[idx] = (
        (slope_f[r_idx, c_idx] > PATCH_SLOPE_MIN_DEG)
        & (np.abs(elev_f[r_idx, c_idx] - DISC_ELEV_M) <= PATCH_ELEV_TOL_M)
        & (ice_f[r_idx, c_idx] == 0.0)
        & np.isfinite(lia_f[r_idx, c_idx])
        & (np.hypot(GX.ravel()[idx] - dcx, GY.ravel()[idx] - dcy)
           >= CONTROL_SEP_M)
        & (np.hypot(GX.ravel()[idx] - mcx, GY.ravel()[idx] - mcy)
           >= CONTROL_EXCL_MEENA_M)
    )
    cand_x = GX.ravel()[keep]
    cand_y = GY.ravel()[keep]
    rng = np.random.default_rng(PATCH_SEED)
    n_draw = min(PATCH_N, cand_x.size)
    pick = rng.choice(cand_x.size, size=n_draw, replace=False) \
        if cand_x.size else np.array([], dtype=int)
    patches = []
    for k in pick:
        lon, lat = warp_transform(dem_crs, "EPSG:4326",
                                  [float(cand_x[k])], [float(cand_y[k])])
        # centre stats are filled in below; NaN placeholders here
        patches.append({"lon": float(lon[0]), "lat": float(lat[0]),
                        "slope_deg": float("nan"), "elev_m": float("nan")})
    # fill centre stats (slope/elev at the centre pixel) for the record
    for p in patches:
        xs, ys = warp_transform("EPSG:4326", dem_crs, [p["lon"]], [p["lat"]])
        inv2 = ~dem_transform
        c2, r2 = inv2 @ (float(xs[0]), float(ys[0]))
        ci2, ri2 = int(round(c2)), int(round(r2))
        p["slope_deg"] = float(slope_f[ri2, ci2])
        p["elev_m"] = float(elev_f[ri2, ci2])
    return patches, int(cand_x.size)


def cmd_gen_controls(track: str, ref_zip: str, dem_paths, rgi_path: str,
                     out_path: str, force: bool = False,
                     patches_out: str = None) -> int:
    """Generate and freeze the 120 matched control discs for one track.

    Reads ONLY the incidence map from the reference product (geometry, not
    a result) plus the DEM and RGI outlines. Writes the control list to
    out_path. Refuses to overwrite an existing file unless --force.
    """
    if os.path.exists(out_path) and not force:
        print(f"REFUSING to overwrite existing controls file {out_path} "
              f"(controls are frozen once written; use --force to regenerate)")
        return 2
    from scipy.ndimage import uniform_filter

    print(f"gen-controls track={track} ref_zip={ref_zip}")
    inc_arr, inc_profile, inc_nodata = read_band(ref_zip, BAND_SUFFIXES["inc"])
    inc_transform = inc_profile["transform"]
    inc_crs = inc_profile["crs"]
    print(f"  incidence map: {inc_arr.shape} {inc_crs} "
          f"nodata={inc_nodata}")

    print("  building UTM DEM ...")
    elev, dem_transform, dem_crs = build_utm_dem(dem_paths)
    slope, aspect = slope_aspect(elev, DEM_RES_M)
    print("  building RGI ice mask ...")
    ice = build_ice_mask_utm(elev.shape, dem_transform, dem_crs, rgi_path)

    # Resample the incidence map onto the DEM grid (bilinear, geometry only).
    from rasterio.warp import reproject, Resampling
    lia = np.full(elev.shape, np.nan, dtype=np.float32)
    reproject(
        source=inc_arr,
        destination=lia,
        src_transform=inc_transform,
        src_crs=inc_crs,
        dst_transform=dem_transform,
        dst_crs=dem_crs,
        resampling=Resampling.bilinear,
        src_nodata=inc_nodata,
        dst_nodata=np.nan,
    )
    lia_deg = np.degrees(lia)

    # --- the disc's own recomputed stats (check vs pre-registered values)
    d_slope, _ = _disc_window_stats(slope, dem_transform, DISC_LON, DISC_LAT,
                                    DISC_R_M, dem_crs)
    d_aspect, _ = _disc_circmean_aspect(aspect, dem_transform, DISC_LON,
                                        DISC_LAT, DISC_R_M, dem_crs)
    d_elev, _ = _disc_window_stats(elev, dem_transform, DISC_LON, DISC_LAT,
                                   DISC_R_M, dem_crs)
    d_lia, _ = _disc_window_stats(lia_deg, dem_transform, DISC_LON, DISC_LAT,
                                  DISC_R_M, dem_crs)
    # ice fraction of the disc, computed directly:
    dmask, (dr0, dc0) = disc_window_mask(elev.shape, dem_transform, DISC_LON,
                                         DISC_LAT, DISC_R_M, dem_crs)
    d_ice_frac = float(np.mean(
        ice[dr0:dr0 + dmask.shape[0], dc0:dc0 + dmask.shape[1]][dmask]))
    print(f"  disc recomputed: slope={d_slope:.1f} (pre-reg {DISC_SLOPE_DEG}), "
          f"aspect={d_aspect:.1f} (pre-reg {DISC_ASPECT_DEG}), "
          f"elev={d_elev:.0f} (pre-reg {DISC_ELEV_M}), "
          f"LIA={d_lia:.1f} deg, ice_frac={d_ice_frac:.3f}")
    for name, got, want, tol in (("slope", d_slope, DISC_SLOPE_DEG, 2.0),
                                 ("aspect", d_aspect, DISC_ASPECT_DEG, 15.0),
                                 ("elev", d_elev, DISC_ELEV_M, 100.0)):
        if not np.isfinite(got) or abs(got - want) > tol:
            print(f"  WARNING: recomputed disc {name}={got} differs from "
                  f"pre-registered {want} by more than {tol} — review before "
                  f"using these controls")
    if d_ice_frac > 0.0:
        print(f"  WARNING: recomputed disc ice fraction is {d_ice_frac}, "
              f"pre-registered 0% — review before using these controls")

    # --- candidate pre-filter with box means (fast, whole-grid).
    # Box side ~ disc diameter in DEM pixels (33 px at 30 m). NaN-aware:
    # the GLO-30 DEM has voids, and a plain uniform_filter would blank
    # every window touching a void.
    box = int(round(2 * DISC_R_M / DEM_RES_M)) | 1  # odd
    slope_f = nan_uniform_filter(slope, box)
    elev_f = nan_uniform_filter(elev, box)
    lia_f = nan_uniform_filter(lia_deg, box)
    sin_f = nan_uniform_filter(
        np.where(np.isfinite(aspect), np.sin(np.radians(aspect)), np.nan),
        box)
    cos_f = nan_uniform_filter(
        np.where(np.isfinite(aspect), np.cos(np.radians(aspect)), np.nan),
        box)
    aspect_f = np.degrees(np.arctan2(sin_f, cos_f)) % 360.0
    ice_f = uniform_filter(ice.astype(float), size=box, mode="nearest")

    # --- candidate grid: 100 m spacing, within SEARCH_RADIUS_M of the disc.
    # Vectorised pre-filter on the box-mean grids (a Python loop over ~1M
    # grid points would take minutes; the exact disc stats below are still
    # computed per survivor).
    xs, ys = warp_transform("EPSG:4326", dem_crs, [DISC_LON], [DISC_LAT])
    dcx, dcy = float(xs[0]), float(ys[0])
    mx, my = warp_transform("EPSG:4326", dem_crs, [MEENA_LON], [MEENA_LAT])
    mcx, mcy = float(mx[0]), float(my[0])
    gx = np.arange(dcx - SEARCH_RADIUS_M, dcx + SEARCH_RADIUS_M + 1,
                   CANDIDATE_GRID_M)
    gy = np.arange(dcy - SEARCH_RADIUS_M, dcy + SEARCH_RADIUS_M + 1,
                   CANDIDATE_GRID_M)
    GX, GY = np.meshgrid(gx, gy)
    # DEM cell indices of the candidate centres
    inv = ~dem_transform
    cc, rr = inv @ (GX.ravel(), GY.ravel())
    ci = np.round(cc).astype(int)
    ri = np.round(rr).astype(int)
    inside = (ri >= 0) & (ri < elev.shape[0]) & (ci >= 0) & (ci < elev.shape[1])
    keep = np.zeros(GX.size, dtype=bool)
    idx = np.where(inside)[0]
    r_idx, c_idx = ri[idx], ci[idx]
    asp_diff = np.abs((aspect_f[r_idx, c_idx] - DISC_ASPECT_DEG + 180.0)
                      % 360.0 - 180.0)
    keep[idx] = (
        (np.abs(slope_f[r_idx, c_idx] - DISC_SLOPE_DEG) <= MATCH_SLOPE_TOL_DEG)
        & (asp_diff <= MATCH_ASPECT_TOL_DEG)
        & (np.abs(elev_f[r_idx, c_idx] - DISC_ELEV_M) <= MATCH_ELEV_TOL_M)
        & np.isfinite(lia_f[r_idx, c_idx])
        & (np.abs(lia_f[r_idx, c_idx] - d_lia) <= MATCH_LIA_TOL_DEG)
        & (ice_f[r_idx, c_idx] == 0.0)
        & (np.hypot(GX.ravel()[idx] - dcx, GY.ravel()[idx] - dcy)
           >= CONTROL_SEP_M)
        & (np.hypot(GX.ravel()[idx] - mcx, GY.ravel()[idx] - mcy)
           >= CONTROL_EXCL_MEENA_M)
    )
    cand = [(float(x), float(y)) for x, y in
            zip(GX.ravel()[keep], GY.ravel()[keep])]
    print(f"  pre-filter candidates: {len(cand)}")

    # --- exact disc stats for the survivors, then seeded greedy selection
    rng = np.random.default_rng(CONTROL_SEED)
    order = rng.permutation(len(cand))
    exact = []
    for idx in order:
        x, y = cand[idx]
        lon, lat = warp_transform(dem_crs, "EPSG:4326", [x], [y])
        lon, lat = float(lon[0]), float(lat[0])
        # disc must lie fully inside the DEM grid (not clipped at an edge)
        m_dem, (r0d, c0d) = disc_window_mask(
            elev.shape, dem_transform, lon, lat, DISC_R_M, dem_crs)
        n_disc = int(np.count_nonzero(m_dem))
        if (r0d == 0 or c0d == 0
                or r0d + m_dem.shape[0] >= elev.shape[0]
                or c0d + m_dem.shape[1] >= elev.shape[1]):
            continue
        s_mean, n1 = _disc_window_stats(slope, dem_transform, lon, lat,
                                        DISC_R_M, dem_crs)
        a_mean, n2 = _disc_circmean_aspect(aspect, dem_transform, lon, lat,
                                           DISC_R_M, dem_crs)
        e_mean, n3 = _disc_window_stats(elev, dem_transform, lon, lat,
                                        DISC_R_M, dem_crs)
        l_med, n4 = _disc_window_stats(lia_deg, dem_transform, lon, lat,
                                       DISC_R_M, dem_crs)
        if n4 != n_disc:
            continue  # disc extends outside the LIA footprint
        ice_frac = float(np.mean(
            ice[r0d:r0d + m_dem.shape[0],
                c0d:c0d + m_dem.shape[1]][m_dem]))
        if not all(np.isfinite(v) for v in (s_mean, a_mean, e_mean, l_med)):
            continue
        if abs(s_mean - DISC_SLOPE_DEG) > MATCH_SLOPE_TOL_DEG:
            continue
        if circ_deg(a_mean, DISC_ASPECT_DEG) > MATCH_ASPECT_TOL_DEG:
            continue
        if abs(e_mean - DISC_ELEV_M) > MATCH_ELEV_TOL_M:
            continue
        if abs(l_med - d_lia) > MATCH_LIA_TOL_DEG:
            continue
        if ice_frac > 0.0:
            continue
        ux, uy = warp_transform("EPSG:4326", dem_crs, [lon], [lat])
        exact.append({
            "lon": lon, "lat": lat,
            "slope_deg": s_mean, "aspect_deg": a_mean,
            "elev_m": e_mean, "lia_med_deg": l_med,
            "ice_frac": ice_frac,
            "_x": float(ux[0]), "_y": float(uy[0]),
        })
    print(f"  exact-filter survivors: {len(exact)}")

    accepted = greedy_select(
        [(c["_x"], c["_y"], c) for c in exact],
        CONTROL_N, (CONTROL_SEP_M,) + CONTROL_SEP_RELAX_M)
    print(f"  accepted controls: {len(accepted)} (target {CONTROL_N})")
    if len(accepted) < CONTROL_N:
        print(f"  WARNING: only {len(accepted)} controls found — the verdict "
              f"percentiles will use n={len(accepted)}")
    for c in accepted:
        c.pop("_x", None)
        c.pop("_y", None)

    doc = {
        "test": "T-7 full Sentinel-1 rock-disc test",
        "track": track,
        "seed": CONTROL_SEED,        "disc": {"lon": DISC_LON, "lat": DISC_LAT, "radius_m": DISC_R_M,
                 "slope_deg": DISC_SLOPE_DEG, "aspect_deg": DISC_ASPECT_DEG,
                 "elev_m": DISC_ELEV_M},
        "disc_recomputed": {"slope_deg": d_slope, "aspect_deg": d_aspect,
                            "elev_m": d_elev, "lia_med_deg": d_lia,
                            "ice_frac": d_ice_frac},
        "matching": {
            "slope_tol_deg": MATCH_SLOPE_TOL_DEG,
            "aspect_tol_deg": MATCH_ASPECT_TOL_DEG,
            "elev_tol_m": MATCH_ELEV_TOL_M,
            "lia_tol_deg": MATCH_LIA_TOL_DEG,
            "ice_rule": "0 RGI cells in disc",
            "min_sep_from_disc_m": CONTROL_SEP_M,
            "min_sep_between_controls_m": CONTROL_SEP_M,
            "separation_relaxations_m": list(CONTROL_SEP_RELAX_M),
            "excl_meena_m": CONTROL_EXCL_MEENA_M,
            "search_radius_m": SEARCH_RADIUS_M,
            "candidate_grid_m": CANDIDATE_GRID_M,
        },
        "provenance": {
            "ref_zip": os.path.basename(ref_zip),
            "dem": [os.path.basename(p) for p in dem_paths],
            "rgi": os.path.basename(rgi_path),
            "lia_source": "reference product _inc_map.tif (geometry only)",
            "n_prefilter_candidates": len(cand),
            "n_exact_survivors": len(exact),
        },
        "n_controls": len(accepted),
        "controls": accepted,
    }
    with open(out_path, "w") as fh:
        json.dump(doc, fh, indent=2)
    print(f"  wrote {out_path} ({len(accepted)} controls, FROZEN)")
    # --- Budhi-style random steep patches (second null, R14/R15)
    patches, n_patch_cand = gen_patch_centres(
        slope_f, elev_f, ice_f, lia_f, dem_transform, dem_crs,
        dcx, dcy, mcx, mcy)
    print(f"  patch candidates: {n_patch_cand}; drawn: {len(patches)} "
          f"(target {PATCH_N}, seed {PATCH_SEED})")
    patches_path = patches_out or out_path.replace("controls", "patches")
    if os.path.abspath(patches_path) == os.path.abspath(out_path):
        print(f"ERROR: patches output path equals the controls output path "
              f"({out_path}) — the patches file would overwrite the frozen "
              f"controls file. Pass --patches-out explicitly, or name "
              f"--out with 'controls' in it.")
        return 2
    pdoc = {
        "test": "T-7 full Sentinel-1 rock-disc test",
        "track": track,
        "seed": PATCH_SEED,
        "design": "Budhi-style random steep patches (bmove.py)",
        "patch": {"size_px": PATCH_SIZE_PX, "slope_min_deg": PATCH_SLOPE_MIN_DEG,
                  "elev_tol_m": PATCH_ELEV_TOL_M,
                  "ring_in_m": PATCH_RING_IN_M, "ring_out_m": PATCH_RING_OUT_M,
                  "ring_slope_min_deg": PATCH_RING_SLOPE_MIN_DEG,
                  "corr_gate": PATCH_CORR_GATE,
                  "min_usable_px": PATCH_MIN_USABLE_PX},
        "disc_ring": {"ring_in_m": DISC_RING_IN_M,
                      "ring_out_m": DISC_RING_OUT_M,
                      "ring_slope_min_deg": PATCH_RING_SLOPE_MIN_DEG},
        "provenance": {
            "ref_zip": os.path.basename(ref_zip),
            "n_patch_candidates": n_patch_cand,
        },
        "n_patches": len(patches),
        "patches": patches,
    }
    with open(patches_path, "w") as fh:
        json.dump(pdoc, fh, indent=2)
    print(f"  wrote {patches_path} ({len(patches)} patches, FROZEN)")
    rc = 0
    if len(accepted) == 0:
        print("  NO CONTROLS FOUND: the matched-disc null is empty. "
              "Do NOT run extract. Decide on a DOCUMENTED change first "
              "(wider search radius or looser matching tolerances, chosen "
              "on terrain grounds BEFORE any displacement is read), "
              "re-run gen-controls with --force, and record the change "
              "in the run log.")
        rc = 1
    elif len(accepted) < CONTROL_MIN_N:
        # EXPECTED at these tolerances (R14): the disc path is
        # under-powered and the patch null is the operative verdict path.
        # This is not a failure — proceed to extract.
        print(f"  DISC PATH UNDER-POWERED (n={len(accepted)} < "
              f"{CONTROL_MIN_N}): expected at these tolerances (R14); "
              f"the patch null is the operative verdict path. "
              f"Proceed to extract.")
    if len(patches) < 100:
        print(f"  TOO FEW PATCHES (n={len(patches)} < 100): the patch null "
              f"is under-powered too. Do NOT run extract; widen the "
              f"search radius or loosen the patch criteria (documented, "
              f"before any displacement is read) and re-run gen-controls "
              f"with --force.")
        rc = 1
    return rc

# ---------------------------------------------------------------- extract


def stats_for_disc(bands: dict, masks: dict, transform, crs: str,
                   lon: float, lat: float, radius_m: float = DISC_R_M):
    """Windowed per-disc stats from full band arrays.

    Also returns the disc's usable mask (base64-packed bits) and its window
    origin/shape, so the aggregation step can compute the TRUE usable
    fraction intersected across pairs (Sah's n=3,945 style), not just the
    minimum of the per-pair fractions.
    """
    import base64
    mask, (r0, c0) = disc_window_mask(bands["los"].shape, transform, lon, lat,
                                      radius_m, crs)
    h, w = mask.shape
    wb = {k: v[r0:r0 + h, c0:c0 + w] for k, v in bands.items()}
    wm = {k: v[r0:r0 + h, c0:c0 + w] for k, v in masks.items()}
    st = disc_stats_from_arrays(wb, wm, mask)
    st["clipped"] = bool(r0 == 0 or c0 == 0
                         or r0 + h >= bands["los"].shape[0]
                         or c0 + w >= bands["los"].shape[1])
    # usable mask restricted to the disc, packed for JSON storage
    usable = wm["los"] & wm["corr"] & wm["inc"]
    inc_deg = np.degrees(wb["inc"])
    usable &= inc_deg <= LIA_MAX_DEG
    st["usable_mask_b64"] = base64.b64encode(
        np.packbits((usable & mask).ravel()).tobytes()).decode("ascii")
    st["usable_window"] = [int(r0), int(c0), int(h), int(w)]
    st["usable_mask_nbits"] = int(mask.size)
    return st


def read_pair_bands(zip_path: str):
    """Read the five needed bands of one product. Returns (bands, masks, profile)."""
    bands, masks = {}, {}
    profile = None
    for key, suffix in BAND_SUFFIXES.items():
        arr, prof, nodata = read_band(zip_path, suffix)
        bands[key] = arr
        masks[key] = valid_mask(arr, nodata)
        if profile is None:
            profile = prof
    # all bands share one grid; assert it
    shapes = {bands[k].shape for k in bands}
    if len(shapes) != 1:
        raise ValueError(f"{zip_path}: band shapes differ: {shapes}")
    return bands, masks, profile


def sample_terrain_at(slope_grid, ice_grid, dem_transform, dem_crs,
                      prod_transform, prod_crs, rows, cols):
    """Sample slope (deg) and ice (bool) DEM grids at product-grid pixels.

    rows/cols: integer arrays of product-grid indices (same shape).
    Returns (slope, ice) arrays of the same shape; slope is NaN and ice is
    True outside the DEM (excluded from rings).
    """
    xs = (prod_transform.c + prod_transform.a * (cols + 0.5)
          + prod_transform.b * (rows + 0.5))
    ys = (prod_transform.f + prod_transform.d * (cols + 0.5)
          + prod_transform.e * (rows + 0.5))
    lons, lats = warp_transform(prod_crs, "EPSG:4326",
                                xs.ravel(), ys.ravel())
    xs2, ys2 = warp_transform("EPSG:4326", dem_crs, lons, lats)
    inv = ~dem_transform
    cc, rr = inv @ (np.array(xs2), np.array(ys2))
    ci = np.round(cc).astype(int)
    ri = np.round(rr).astype(int)
    inside = ((ri >= 0) & (ri < slope_grid.shape[0])
              & (ci >= 0) & (ci < slope_grid.shape[1]))
    slope = np.full(xs.size, np.nan)
    ice = np.ones(xs.size, dtype=bool)
    slope[inside] = slope_grid[ri[inside], ci[inside]]
    ice[inside] = ice_grid[ri[inside], ci[inside]] > 0
    return slope.reshape(rows.shape), ice.reshape(rows.shape)


def ring_stats(los_m, usable, transform, crs, slope_grid, ice_grid,
               dem_transform, dem_crs, lon, lat, ring_in_m, ring_out_m,
               slope_min_deg=PATCH_RING_SLOPE_MIN_DEG):
    """Median LOS over an annulus around (lon, lat) on the product grid.

    los_m: LOS displacement in METRES (the _los_disp.tif band); the
    returned median is in mm. Ring pixels: centre distance in
    [ring_in_m, ring_out_m], sampled slope > slope_min_deg, ice-free,
    and usable. Returns (median_mm, n_px); (NaN, 0) if no ring pixel
    qualifies.
    """
    los_mm = np.asarray(los_m, dtype=np.float32) * 1000.0
    # NOTE: the x1000 is done in float32, exactly like disc_stats_from_arrays,
    # so the same displacement reads the same value in both paths (a float64
    # conversion first would preserve the float32 representation error and
    # make near-ties differ by ~1e-7 mm, which flips strict percentile
    # comparisons).
    xs, ys = warp_transform("EPSG:4326", crs, [lon], [lat])
    cx, cy = float(xs[0]), float(ys[0])
    inv = ~transform
    cc, rr = inv @ (cx, cy)
    c0, r0 = int(round(cc)), int(round(rr))
    res = abs(transform.a)  # square pixels, ~40 m
    half = int(math.ceil(ring_out_m / res)) + 1
    r_lo, r_hi = max(0, r0 - half), min(los_mm.shape[0], r0 + half + 1)
    c_lo, c_hi = max(0, c0 - half), min(los_mm.shape[1], c0 + half + 1)
    if r_hi <= r_lo or c_hi <= c_lo:
        return float("nan"), 0
    rows, cols = np.mgrid[r_lo:r_hi, c_lo:c_hi]
    px = (transform.c + transform.a * (cols + 0.5)
          + transform.b * (rows + 0.5))
    py = (transform.f + transform.d * (cols + 0.5)
          + transform.e * (rows + 0.5))
    dist = np.hypot(px - cx, py - cy)
    ring = (dist >= ring_in_m) & (dist <= ring_out_m)
    if not ring.any():
        return float("nan"), 0
    slope, ice = sample_terrain_at(slope_grid, ice_grid, dem_transform,
                                   dem_crs, transform, crs, rows, cols)
    win_us = usable[r_lo:r_hi, c_lo:c_hi]
    m = ring & (slope > slope_min_deg) & (~ice) & win_us
    vals = los_mm[r_lo:r_hi, c_lo:c_hi][m]
    if vals.size == 0:
        return float("nan"), 0
    return float(np.median(vals)), int(vals.size)


def patch_stats(los_m, corr, usable, transform, crs, slope_grid, ice_grid,
                dem_transform, dem_crs, lon, lat):
    """Budhi-style patch statistic: median(patch LOS) - median(ring LOS).

    los_m: LOS displacement in METRES (the _los_disp.tif band); all
    returned values are in mm. Patch = PATCH_SIZE_PX x PATCH_SIZE_PX px
    window centred on (lon, lat); ring = annulus PATCH_RING_IN_M..
    PATCH_RING_OUT_M around the centre (slope > 35 deg, ice-free,
    usable). Returns a dict; rel_mm is NaN if the patch or the ring has
    no qualifying pixel.
    """
    xs, ys = warp_transform("EPSG:4326", crs, [lon], [lat])
    inv = ~transform
    cc, rr = inv @ (float(xs[0]), float(ys[0]))
    c0, r0 = int(round(cc)), int(round(rr))
    h = PATCH_SIZE_PX // 2
    r_lo, r_hi = max(0, r0 - h), min(los_m.shape[0], r0 + h + 1)
    c_lo, c_hi = max(0, c0 - h), min(los_m.shape[1], c0 + h + 1)
    win_us = usable[r_lo:r_hi, c_lo:c_hi]
    vals = los_m[r_lo:r_hi, c_lo:c_hi][win_us] * 1000.0  # float32, as above
    n_px = int(vals.size)
    corr_med = (float(np.median(corr[r_lo:r_hi, c_lo:c_hi][win_us]))
                if n_px else float("nan"))
    patch_med = float(np.median(vals)) if n_px else float("nan")
    ring_med, ring_n = ring_stats(
        los_m, usable, transform, crs, slope_grid, ice_grid,
        dem_transform, dem_crs, lon, lat, PATCH_RING_IN_M, PATCH_RING_OUT_M)
    rel = (patch_med - ring_med if np.isfinite(patch_med)
           and np.isfinite(ring_med) else float("nan"))
    return {"patch_med_mm": patch_med, "ring_med_mm": ring_med,
            "rel_mm": rel, "n_usable_px": n_px, "n_ring_px": ring_n,
            "corr_med": corr_med}


def extract_pair(zip_path: str, job: dict, controls: list,
                 patches=None, terrain=None):
    """Per-pair extraction for one product. Returns a JSON-able record.

    patches: frozen patch list for this track (or None to skip the patch
    null). terrain: dict with slope/ice DEM grids + transforms (needed for
    rings); required when patches is not None.
    """
    d0, d1 = parse_pair_dates(job["job_name"])
    bands, masks, profile = read_pair_bands(zip_path)
    transform = profile["transform"]
    crs = profile["crs"]
    rec = {
        "job_name": job["job_name"],
        "track": job["track"],
        "pair_class": job["pair_class"],
        "ref_date": d0.isoformat(),
        "sec_date": d1.isoformat(),
        "dt_days": (d1 - d0).days,
        "product": os.path.basename(zip_path),
        "crs": str(crs),
    }
    disc = stats_for_disc(bands, masks, transform, crs, DISC_LON, DISC_LAT)
    rec["disc"] = disc
    ctrl_stats = []
    for c in controls:
        st = stats_for_disc(bands, masks, transform, crs,
                            c["lon"], c["lat"])
        ctrl_stats.append(st)
    usable_ctrl = [s for s in ctrl_stats if s["n_usable_px"] > 0]
    ref = float(np.median([s["los_med_mm"] for s in usable_ctrl])) \
        if usable_ctrl else float("nan")
    rec["controls"] = {
        "n_total": len(controls),
        "n_used": len(usable_ctrl),
        "ref_mm": ref,
        "rel_mm": [None if s["n_usable_px"] == 0 else
                   float(s["los_med_mm"] - ref) for s in ctrl_stats],
        "frac_usable_med": float(np.median(
            [s["frac_usable"] for s in usable_ctrl])) if usable_ctrl
        else float("nan"),
        "corr_med": float(np.median(
            [s["corr_med"] for s in usable_ctrl])) if usable_ctrl
        else float("nan"),
        "amp_med": float(np.median(
            [s["amp_med"] for s in usable_ctrl])) if usable_ctrl
        else float("nan"),
        "lia_med_deg": float(np.median(
            [s["lia_med_deg"] for s in usable_ctrl])) if usable_ctrl
        else float("nan"),
        # per-control amplitude / coherence medians (S2: retained so the
        # pre-registered amplitude percentile and coherence ranking can be
        # reconstructed from the output)
        "amp_med_list": [float(s["amp_med"]) for s in ctrl_stats],
        "corr_med_list": [float(s["corr_med"]) for s in ctrl_stats],
    }
    if disc["n_usable_px"] > 0 and np.isfinite(ref):
        rel = float(disc["los_med_mm"] - ref)
        rec["disc"]["los_rel_mm"] = rel
        rec["disc"]["rate_mm_per_day"] = rel / rec["dt_days"]
        rels = np.array([v for v in rec["controls"]["rel_mm"]
                         if v is not None], dtype=float)
        rec["controls"]["disc_percentile_signed"] = percentile_of(rel, rels)
        rec["controls"]["disc_percentile_abs"] = percentile_of(abs(rel),
                                                               np.abs(rels))
        # R6 diagnostics: disc amplitude percentile and coherence ranking
        # vs the matched controls (per pair)
        amp_list = np.array(rec["controls"]["amp_med_list"], dtype=float)
        corr_list = np.array(rec["controls"]["corr_med_list"], dtype=float)
        rec["controls"]["disc_amp_percentile"] = percentile_of(
            disc["amp_med"], amp_list)
        rec["controls"]["disc_corr_percentile"] = percentile_of(
            disc["corr_med"], corr_list)
    else:
        rec["disc"]["los_rel_mm"] = float("nan")
        rec["disc"]["rate_mm_per_day"] = float("nan")
        rec["controls"]["disc_percentile_signed"] = float("nan")
        rec["controls"]["disc_percentile_abs"] = float("nan")
        rec["controls"]["disc_amp_percentile"] = float("nan")
        rec["controls"]["disc_corr_percentile"] = float("nan")
    # ---- Budhi-style local reference: disc ring + random-patch null (R14)
    if patches is not None and terrain is not None:
        usable_all = (masks["los"] & masks["corr"] & masks["inc"]
                      & (np.degrees(bands["inc"]) <= LIA_MAX_DEG))
        ring_med, ring_n = ring_stats(
            bands["los"], usable_all, transform, crs,
            terrain["slope"], terrain["ice"],
            terrain["dem_transform"], terrain["dem_crs"],
            DISC_LON, DISC_LAT, DISC_RING_IN_M, DISC_RING_OUT_M)
        rec["disc"]["ring_med_mm"] = ring_med
        rec["disc"]["ring_n_px"] = ring_n
        if np.isfinite(ring_med) and disc["n_usable_px"] > 0:
            rec["disc"]["los_rel_ring_mm"] = float(
                disc["los_med_mm"] - ring_med)
            rec["disc"]["rate_ring_mm_per_day"] = float(
                rec["disc"]["los_rel_ring_mm"] / rec["dt_days"])
        else:
            rec["disc"]["los_rel_ring_mm"] = float("nan")
            rec["disc"]["rate_ring_mm_per_day"] = float("nan")
        rels_p = []
        for p in patches:
            st = patch_stats(
                bands["los"], bands["corr"], usable_all, transform, crs,
                terrain["slope"], terrain["ice"],
                terrain["dem_transform"], terrain["dem_crs"],
                p["lon"], p["lat"])
            ok = (st["n_usable_px"] >= PATCH_MIN_USABLE_PX
                  and np.isfinite(st["corr_med"])
                  and st["corr_med"] > PATCH_CORR_GATE
                  and np.isfinite(st["rel_mm"]))
            rels_p.append(float(st["rel_mm"]) if ok else None)
        used_p = np.array([v for v in rels_p if v is not None], dtype=float)
        if used_p.size:
            med, mad, _n = median_mad(used_p)
            p95_abs = float(np.percentile(np.abs(used_p), 95))
            disc_ring = rec["disc"]["los_rel_ring_mm"]
            z = ((disc_ring - med) / mad if np.isfinite(disc_ring)
                 and mad > 0 else float("nan"))
            rec["patches"] = {
                "n_total": len(patches),
                "n_used": int(used_p.size),
                "rel_mm": rels_p,
                "null_med_mm": float(med),
                "null_mad_sigma_mm": float(mad),
                "null_p95_abs_mm": p95_abs,
                "disc_ring_rel_mm": disc_ring,
                "disc_ring_z": float(z) if np.isfinite(z) else float("nan"),
                "disc_ring_percentile_abs": percentile_of(
                    abs(disc_ring), np.abs(used_p))
                if np.isfinite(disc_ring) else float("nan"),
            }
        else:
            rec["patches"] = {
                "n_total": len(patches), "n_used": 0, "rel_mm": rels_p,
                "null_med_mm": float("nan"), "null_mad_sigma_mm": float("nan"),
                "null_p95_abs_mm": float("nan"),
                "disc_ring_rel_mm": rec["disc"]["los_rel_ring_mm"],
                "disc_ring_z": float("nan"),
                "disc_ring_percentile_abs": float("nan"),
            }
    return rec


def _intersected_frac(used):
    """True usable fraction intersected across pairs.

    ANDs the stored per-pair disc usable masks (base64-packed bits). All
    pairs must share the same window origin/shape; otherwise returns the
    minimum per-pair fraction with estimated=True.
    """
    import base64
    if not used:
        return 0.0, True
    wins = {tuple(r["disc"]["usable_window"]) for r in used}
    n_disc = used[0]["disc"]["n_disc_px"]
    if len(wins) != 1 or n_disc == 0:
        fracs = [r["disc"]["frac_usable"] for r in used]
        return (float(min(fracs)) if fracs else 0.0), True
    nbits = used[0]["disc"]["usable_mask_nbits"]
    inter = None
    for r in used:
        raw = base64.b64decode(r["disc"]["usable_mask_b64"])
        bits = np.unpackbits(np.frombuffer(raw, dtype=np.uint8))[:nbits]
        bits = bits.reshape(used[0]["disc"]["usable_window"][2:])
        inter = bits.astype(bool) if inter is None else (inter & bits.astype(bool))
    return float(np.count_nonzero(inter) / n_disc), False


def cumulative_assessment(records, controls_n: int, label: str):
    """Cumulative LOS assessment over a subset of per-pair records.

    records: per-pair records for ONE track, in date order.
    Returns a dict with the cumulative disc value, the control cumulative
    distribution, rates, percentiles and the verdict booleans for this
    window (floor, controls, usable, sign). A pair is skipped if the disc
    has no usable pixels in it (recorded, window shrinks).
    """
    used = [r for r in records if r["disc"]["n_usable_px"] > 0
            and np.isfinite(r["disc"]["los_rel_mm"])]
    skipped = [r["job_name"] for r in records
               if r not in used]
    days = sum(r["dt_days"] for r in used)
    disc_cum = float(sum(r["disc"]["los_rel_mm"] for r in used))
    # per-pair floor / ceiling counts (R5: scored and reported; the
    # verdict itself uses the cumulative rate, not these counts)
    per_pair_abs = [abs(r["disc"]["los_rel_mm"]) for r in used]
    n_above_floor = sum(1 for v in per_pair_abs if v > FLOOR_MM_PER_PAIR)
    n_above_ceiling = sum(1 for v in per_pair_abs if v > CEILING_MM_PER_PAIR)
    # per-control cumulative over the same pairs (control must be usable
    # in every included pair, else it drops out of the distribution)
    ctrl_cum = []
    for i in range(controls_n):
        vals = []
        for r in used:
            v = r["controls"]["rel_mm"][i]
            if v is None:
                vals = None
                break
            vals.append(v)
        if vals is not None:
            ctrl_cum.append(float(sum(vals)))
    ctrl_cum = np.array(ctrl_cum, dtype=float)
    rate_day = disc_cum / days if days else float("nan")
    rate_month = rate_day * DAYS_PER_MONTH if days else float("nan")
    # usable fraction intersected across the window pairs: fraction of disc
    # pixels usable in EVERY included pair (Sah's intersected n). Falls
    # back to the minimum per-pair fraction if the pair windows differ.
    frac_inter, frac_inter_estimated = _intersected_frac(used)
    fracs = [r["disc"]["frac_usable"] for r in used]
    frac_min = float(min(fracs)) if fracs else 0.0
    frac_med = float(np.median(fracs)) if fracs else 0.0
    # sign consistency: fraction of pairs sharing the cumulative sign
    signs = [1 if r["disc"]["los_rel_mm"] >= 0 else -1 for r in used]
    cum_sign = 1 if disc_cum >= 0 else -1
    sign_frac = (float(np.mean([s == cum_sign for s in signs]))
                 if signs else 0.0)
    p95_abs = float(np.percentile(np.abs(ctrl_cum), 95)) if ctrl_cum.size else float("nan")
    pct_signed = percentile_of(disc_cum, ctrl_cum)
    pct_abs = percentile_of(abs(disc_cum), np.abs(ctrl_cum))
    return {
        "label": label,
        "pairs_used": [r["job_name"] for r in used],
        "pairs_skipped": skipped,
        "pairs_total": len(used),
        "pairs_above_floor_mm_per_pair": n_above_floor,
        "pairs_above_ceiling_mm_per_pair": n_above_ceiling,
        "days": days,
        "disc_cum_mm": disc_cum,
        "rate_mm_per_day": rate_day,
        "rate_mm_per_month": rate_month,
        "disc_cum_percentile_signed": pct_signed,
        "disc_cum_percentile_abs": pct_abs,
        "control_cum_p95_abs_mm": p95_abs,
        "control_cum_n": int(ctrl_cum.size),
        "frac_usable_min": frac_min,
        "frac_usable_med": frac_med,
        "frac_usable_intersected": frac_inter,
        "frac_intersected_estimated": frac_inter_estimated,
        "sign_consistency_frac": sign_frac,
        "cum_sign": cum_sign,
        "floor_pass": bool(abs(rate_month) > FLOOR_MM_PER_MONTH) if days else False,
        "control_pass_mag": bool(abs(disc_cum) > p95_abs) if ctrl_cum.size else False,
        "usable_pass": bool(frac_inter >= USABLE_FRAC_MIN),
        "sign_pass": bool(sign_frac >= SIGN_CONSISTENCY_MIN),
    }


def cumulative_patch_assessment(records, label: str):
    """Cumulative ring-relative LOS assessment vs the random-patch null.

    records: per-pair records for ONE track, in date order (must carry the
    "patches" block from extract_pair). Per patch, the cumulative is the
    sum of its per-pair relative values over the window pairs; a patch
    enters the cumulative null only if it was usable in EVERY included
    pair. The disc's cumulative is the sum of its per-pair ring-relative
    values. Returns the same verdict booleans as cumulative_assessment
    (floor, patch null, usable, sign) for this window.
    """
    used = [r for r in records if "patches" in r
            and r["disc"]["n_usable_px"] > 0
            and np.isfinite(r["disc"].get("los_rel_ring_mm", float("nan")))]
    skipped = [r["job_name"] for r in records if r not in used]
    days = sum(r["dt_days"] for r in used)
    disc_cum = float(sum(r["disc"]["los_rel_ring_mm"] for r in used))
    # per-pair floor / ceiling counts on the ring-relative values (R5)
    per_pair_abs = [abs(r["disc"]["los_rel_ring_mm"]) for r in used]
    n_above_floor = sum(1 for v in per_pair_abs if v > FLOOR_MM_PER_PAIR)
    n_above_ceiling = sum(1 for v in per_pair_abs if v > CEILING_MM_PER_PAIR)
    n_patches = len(used[0]["patches"]["rel_mm"]) if used else 0
    patch_cum = []
    for i in range(n_patches):
        vals = [r["patches"]["rel_mm"][i] for r in used]
        if all(v is not None for v in vals):
            patch_cum.append(float(sum(vals)))
    patch_cum = np.array(patch_cum, dtype=float)
    rate_day = disc_cum / days if days else float("nan")
    rate_month = rate_day * DAYS_PER_MONTH if days else float("nan")
    frac_inter, frac_inter_estimated = _intersected_frac(used)
    fracs = [r["disc"]["frac_usable"] for r in used]
    frac_min = float(min(fracs)) if fracs else 0.0
    signs = [1 if r["disc"]["los_rel_ring_mm"] >= 0 else -1 for r in used]
    cum_sign = 1 if disc_cum >= 0 else -1
    sign_frac = (float(np.mean([s == cum_sign for s in signs]))
                 if signs else 0.0)
    med, mad, _n = median_mad(patch_cum)
    z = ((disc_cum - med) / mad if patch_cum.size and mad > 0
         else float("nan"))
    p95_abs = (float(np.percentile(np.abs(patch_cum), 95))
               if patch_cum.size else float("nan"))
    pct_abs = percentile_of(abs(disc_cum), np.abs(patch_cum))
    return {
        "label": label,
        "pairs_used": [r["job_name"] for r in used],
        "pairs_skipped": skipped,
        "pairs_total": len(used),
        "pairs_above_floor_mm_per_pair": n_above_floor,
        "pairs_above_ceiling_mm_per_pair": n_above_ceiling,
        "days": days,
        "disc_cum_ring_mm": disc_cum,
        "rate_mm_per_day": rate_day,
        "rate_mm_per_month": rate_month,
        "disc_cum_z": float(z) if np.isfinite(z) else float("nan"),
        "disc_cum_percentile_abs": pct_abs,
        "patch_cum_p95_abs_mm": p95_abs,
        "patch_cum_n": int(patch_cum.size),
        "frac_usable_min": frac_min,
        "frac_usable_intersected": frac_inter,
        "frac_intersected_estimated": frac_inter_estimated,
        "sign_consistency_frac": sign_frac,
        "cum_sign": cum_sign,
        "floor_pass": bool(abs(rate_month) > FLOOR_MM_PER_MONTH) if days else False,
        "patch_pass": bool(abs(disc_cum) > p95_abs and abs(z) > 2.0)
        if patch_cum.size and np.isfinite(z) else False,
        "usable_pass": bool(frac_inter >= USABLE_FRAC_MIN),
        "sign_pass": bool(sign_frac >= SIGN_CONSISTENCY_MIN),
    }


def cmd_extract(products_dir: str, manifest_path: str, controls_desc: str,
                controls_asc: str, patches_desc: str, patches_asc: str,
                dem_paths, rgi_path: str, out_dir: str) -> int:
    """Run the full per-pair extraction and the verdict assessment."""
    for p in (controls_desc, controls_asc, patches_desc, patches_asc):
        if not os.path.exists(p):
            print(f"ERROR: file missing: {p}\n"
                  f"Run gen-controls first and freeze the control/patch "
                  f"lists before any displacement is read.")
            return 2
    with open(manifest_path) as fh:
        manifest = json.load(fh)
    with open(controls_desc) as fh:
        cdesc = json.load(fh)
    with open(controls_asc) as fh:
        casc = json.load(fh)
    with open(patches_desc) as fh:
        pdesc = json.load(fh)
    with open(patches_asc) as fh:
        pasc = json.load(fh)
    # S8: refuse to run on swapped control/patch files
    for doc, expect, label in ((cdesc, "descending", "controls-desc"),
                               (casc, "ascending", "controls-asc"),
                               (pdesc, "descending", "patches-desc"),
                               (pasc, "ascending", "patches-asc")):
        got = doc.get("track")
        if got != expect:
            print(f"ERROR: {label} file has track={got!r}, expected "
                  f"{expect!r} — the files may be swapped. Refusing to run.")
            return 2
    controls = {"descending": cdesc["controls"],
                "ascending": casc["controls"]}
    patches = {"descending": pdesc["patches"],
               "ascending": pasc["patches"]}
    print(f"controls: descending n={len(controls['descending'])}, "
          f"ascending n={len(controls['ascending'])}; "
          f"patches: descending n={len(patches['descending'])}, "
          f"ascending n={len(patches['ascending'])}")
    # terrain grids for the rings (slope + ice), built once
    print("  building UTM DEM ...")
    elev, dem_transform, dem_crs = build_utm_dem(dem_paths)
    slope_grid, _aspect_grid = slope_aspect(elev, DEM_RES_M)
    print("  building RGI ice mask ...")
    ice_grid = build_ice_mask_utm(elev.shape, dem_transform, dem_crs,
                                  rgi_path)
    terrain = {"slope": slope_grid, "ice": ice_grid,
               "dem_transform": dem_transform, "dem_crs": dem_crs}

    os.makedirs(out_dir, exist_ok=True)
    pair_records = []
    for job in sorted(manifest["jobs"], key=lambda j: j["job_name"]):
        entry = job["files"][0]
        zpath = find_product_zip(products_dir, entry["filename"])
        got_sha = sha256_file(zpath)
        if got_sha != entry["sha256"]:
            print(f"ERROR: sha256 mismatch for {entry['filename']} "
                  f"(manifest {entry['sha256'][:12]}... vs file "
                  f"{got_sha[:12]}...) — refusing to extract")
            return 3
        print(f"extracting {job['job_name']} ({job['track']}, "
              f"{job['pair_class']}) ...")
        rec = extract_pair(zpath, job, controls[job["track"]],
                           patches[job["track"]], terrain)
        rec["sha256"] = got_sha
        pair_records.append(rec)
        d = rec["disc"]
        print(f"  disc: usable {d['n_usable_px']}/{d['n_disc_px']} "
              f"({d['frac_usable']:.2f}) los_rel "
              f"{d['los_rel_mm']:+.2f} mm "
              f"({d['rate_mm_per_day']:+.3f} mm/day) "
              f"phase-check diff {d['phase_check_diff_mm']:.3f} mm "
              f"corr {d['corr_med']:.2f}")

    # Method string from achieved run metadata (round-20 fix): the
    # pre-registered control target is CONTROL_N (120 per track), but the
    # achieved matched-control count is len(controls[track]) — 7 per track
    # in the executed run. The archived t7_results.json still carries the
    # stale "120 matched controls" string; see the adjacent
    # t7_results_erratum.json (its corrected value is reproduced exactly
    # here when both tracks have the same achieved count).
    n_ctrl = {"descending": len(controls["descending"]),
              "ascending": len(controls["ascending"])}
    if n_ctrl["descending"] == n_ctrl["ascending"]:
        method_controls = (f"median of {n_ctrl['descending']} "
                           "matched controls per track")
    else:
        method_controls = (f"median of {n_ctrl['descending']} matched "
                           f"controls descending, {n_ctrl['ascending']} "
                           "ascending")
    results = {
        "test": "T-7 full Sentinel-1 rock-disc test",
        "method": ("HyP3 INSAR_GAMMA _los_disp.tif, per-pair stable-ground "
                   f"re-reference ({method_controls})"),
        "pre_registered_control_target": CONTROL_N,
        "matched_control_count": n_ctrl,
        "disc": {"lon": DISC_LON, "lat": DISC_LAT, "radius_m": DISC_R_M,
                 "slope_deg": DISC_SLOPE_DEG, "aspect_deg": DISC_ASPECT_DEG,
                 "elev_m": DISC_ELEV_M},
        "thresholds": {
            "floor_mm_per_month": FLOOR_MM_PER_MONTH,
            "floor_mm_per_pair": FLOOR_MM_PER_PAIR,
            "ceiling_mm_per_pair": CEILING_MM_PER_PAIR,
            "usable_frac_min": USABLE_FRAC_MIN,
            "sign_consistency_min": SIGN_CONSISTENCY_MIN,
        },
        "manifest": os.path.basename(manifest_path),
        "pairs": pair_records,
        "tracks": {},
    }

    for track, heading in (("descending", HEADING_DESC_DEG),
                           ("ascending", HEADING_ASC_DEG)):
        trecs = [r for r in pair_records if r["track"] == track]
        pre = [r for r in trecs if r["pair_class"] == "pre-collapse"]
        event = [r for r in trecs if r["pair_class"] == "event-spanning"]
        n_ctrl = len(controls[track])
        # expected downslope LOS sign from the disc's median LIA
        lias = [r["disc"]["lia_med_deg"] for r in pre
                if np.isfinite(r["disc"]["lia_med_deg"])]
        lia_med = float(np.median(lias)) if lias else float("nan")
        exp_sign = expected_downslope_los_sign(
            heading, math.radians(lia_med)) if np.isfinite(lia_med) else None
        sens = los_sensitivity_downslope(
            heading, math.radians(lia_med)) if np.isfinite(lia_med) else float("nan")
        # primary window: pairs inside [PRIMARY_START, PRIMARY_END]
        prim = [r for r in pre
                if PRIMARY_START <= date.fromisoformat(r["ref_date"])
                and date.fromisoformat(r["sec_date"]) <= PRIMARY_END]
        sec = pre  # all pre-collapse pairs
        fake_date = FAKE_EVENT_DESC if track == "descending" else FAKE_EVENT_ASC
        fake = [r for r in pre
                if date.fromisoformat(r["sec_date"]) <= fake_date]
        a_prim = cumulative_assessment(prim, n_ctrl, "primary 7 Jul-24 Aug 2026")
        a_sec = cumulative_assessment(sec, n_ctrl, "secondary all pre-collapse")
        a_fake = cumulative_assessment(fake, n_ctrl,
                                       f"fake-event to {fake_date.isoformat()}")
        # verdict: floor + controls (magnitude AND expected sign) + usable
        # + sign consistency, on THIS track; support needs BOTH tracks.
        for a in (a_prim, a_sec, a_fake):
            a["control_pass"] = bool(
                a["control_pass_mag"] and a["cum_sign"] == exp_sign)
            a["track_supported"] = bool(
                a["floor_pass"] and a["control_pass"] and a["usable_pass"]
                and a["sign_pass"])
        # ---- patch-null verdict (R14): ring-relative disc vs random patches
        ap_prim = cumulative_patch_assessment(prim, "primary 7 Jul-24 Aug 2026")
        ap_sec = cumulative_patch_assessment(sec, "secondary all pre-collapse")
        ap_fake = cumulative_patch_assessment(fake,
                                              f"fake-event to {fake_date.isoformat()}")
        for ap in (ap_prim, ap_sec, ap_fake):
            ap["patch_pass_sign"] = bool(
                ap["patch_pass"] and ap["cum_sign"] == exp_sign)
            ap["track_supported"] = bool(
                ap["floor_pass"] and ap["patch_pass_sign"]
                and ap["usable_pass"] and ap["sign_pass"])
        # ICIMOD-rate falsification check (pre-collapse pairs only)
        icimod_hits = [
            {"job": r["job_name"], "los_rel_mm": r["disc"]["los_rel_mm"],
             "frac_usable": r["disc"]["frac_usable"],
             "corr_med": r["disc"]["corr_med"]}
            for r in pre
            if np.isfinite(r["disc"]["los_rel_mm"])
            and abs(r["disc"]["los_rel_mm"]) >= ICIMOD_PAIR_MM
            and r["disc"]["frac_usable"] >= 0.5
            and r["disc"]["corr_med"] >= COHERENCE_GATE]
        decorr_pairs = [r["job_name"] for r in pre
                        if r["disc"]["frac_usable"] < 0.10]
        # amplitude / coherence diagnostics (R6/S2): median disc percentile
        # across the pre-collapse pairs
        def _med_pct(key):
            vals = [r["controls"][key] for r in pre
                    if np.isfinite(r["controls"].get(key, float("nan")))]
            return float(np.median(vals)) if vals else float("nan")
        amp_pct_med = _med_pct("disc_amp_percentile")
        corr_pct_med = _med_pct("disc_corr_percentile")
        results["tracks"][track] = {
            "heading_deg": heading,
            "disc_lia_med_deg": lia_med,
            "expected_downslope_los_sign": exp_sign,
            "los_sensitivity_downslope": sens,
            "primary": a_prim,
            "secondary": a_sec,
            "fake_event": a_fake,
            "patch_primary": ap_prim,
            "patch_secondary": ap_sec,
            "patch_fake_event": ap_fake,
            "history_first_two_pairs": [
                {"job": r["job_name"],
                 "los_rel_mm": r["disc"]["los_rel_mm"],
                 "rate_mm_per_day": r["disc"]["rate_mm_per_day"]}
                for r in pre[:2]],
            "event_spanning": [
                {"job": r["job_name"],
                 "los_rel_mm": r["disc"]["los_rel_mm"],
                 "frac_usable": r["disc"]["frac_usable"],
                 "corr_med": r["disc"]["corr_med"]}
                for r in event],
            "icimod_rate_hits": icimod_hits,
            "decorrelated_pairs": decorr_pairs,
            "amp_percentile_med": amp_pct_med,
            "corr_percentile_med": corr_pct_med,
            "phase_check_max_diff_mm": max(
                (r["disc"]["phase_check_diff_mm"] for r in trecs
                 if np.isfinite(r["disc"]["phase_check_diff_mm"])),
                default=float("nan")),
        }

    d_sup = results["tracks"]["descending"]["primary"]["track_supported"]
    a_sup = results["tracks"]["ascending"]["primary"]["track_supported"]
    d_patch = results["tracks"]["descending"]["patch_primary"]["track_supported"]
    a_patch = results["tracks"]["ascending"]["patch_primary"]["track_supported"]
    n_desc = len(controls["descending"])
    n_asc = len(controls["ascending"])
    disc_powered = bool(n_desc >= CONTROL_MIN_N and n_asc >= CONTROL_MIN_N)
    # Operative verdict path (R14): the matched-disc null is operative only
    # if it is powered (n>=30 on both tracks); otherwise the pre-registered
    # random-patch null is operative. Both paths are always computed and
    # reported; the choice of operative path was fixed before any
    # displacement was read.
    if disc_powered:
        operative_supported = bool(d_sup and a_sup)
        operative_path = "matched-disc controls"
    else:
        operative_supported = bool(d_patch and a_patch)
        operative_path = "random-patch null"
    # S6: fake-event control must be NULL on both tracks and both paths
    fake_clean = bool(
        not results["tracks"]["descending"]["fake_event"]["track_supported"]
        and not results["tracks"]["ascending"]["fake_event"]["track_supported"]
        and not results["tracks"]["descending"]["patch_fake_event"]["track_supported"]
        and not results["tracks"]["ascending"]["patch_fake_event"]["track_supported"])
    results["verdict"] = {
        "supported_both_tracks": operative_supported,
        "supported_descending_only": bool(
            (d_sup and not a_sup) if disc_powered else (d_patch and not a_patch)),
        "supported_ascending_only": bool(
            (a_sup and not d_sup) if disc_powered else (a_patch and not d_patch)),
        "fake_event_clean": fake_clean,
        "operative_path": operative_path,
        "disc_path_powered": disc_powered,
        "disc_path": {"supported_both_tracks": bool(d_sup and a_sup),
                      "descending": d_sup, "ascending": a_sup,
                      "n_controls_descending": n_desc,
                      "n_controls_ascending": n_asc},
        "patch_path": {"supported_both_tracks": bool(d_patch and a_patch),
                       "descending": d_patch, "ascending": a_patch},
        "note": "SUPPORTED requires floor + null + usable + sign on BOTH "
                "tracks in the PRIMARY window, on the operative path. "
                "Anything else is UNPROVEN (not disproven) — report the bound.",
    }

    out_json = os.path.join(out_dir, "t7_results.json")
    with open(out_json, "w") as fh:
        json.dump(results, fh, indent=2)
    print(f"wrote {out_json}")

    # ---- human-readable summary
    lines = []
    lines.append("# T-7 full Sentinel-1 rock-disc test — extraction summary\n")
    lines.append(f"Disc: {DISC_LON} E, {DISC_LAT} N, r={DISC_R_M:.0f} m; "
                 f"slope {DISC_SLOPE_DEG} deg, aspect {DISC_ASPECT_DEG} deg, "
                 f"elev {DISC_ELEV_M} m.\n")
    lines.append(f"Floor: {FLOOR_MM_PER_MONTH} mm/month LOS "
                 f"({FLOOR_MM_PER_PAIR} mm/pair); ceiling: "
                 f"{CEILING_MM_PER_PAIR} mm/pair (half-fringe).\n")
    for track in ("descending", "ascending"):
        t = results["tracks"][track]
        a = t["primary"]
        lines.append(f"## {track} (heading {t['heading_deg']} deg, "
                     f"disc LIA {t['disc_lia_med_deg']:.1f} deg, expected "
                     f"downslope LOS sign {t['expected_downslope_los_sign']:+d}, "
                     f"sensitivity {t['los_sensitivity_downslope']:.2f})\n")
        lines.append(f"- Primary window ({a['label']}): cumulative LOS "
                     f"{a['disc_cum_mm']:+.2f} mm over {a['days']} d = "
                     f"{a['rate_mm_per_day']:+.3f} mm/day = "
                     f"{a['rate_mm_per_month']:+.2f} mm/month.\n")
        lines.append(f"- Control percentile (signed): "
                     f"{a['disc_cum_percentile_signed']:.1f}; (abs): "
                     f"{a['disc_cum_percentile_abs']:.1f}; control p95 |cum| "
                     f"{a['control_cum_p95_abs_mm']:.2f} mm "
                     f"(n={a['control_cum_n']}).\n")
        lines.append(f"- Floor pass: {a['floor_pass']}; control pass: "
                     f"{a['control_pass']}; usable pass "
                     f"(intersected frac {a['frac_usable_intersected']:.2f} "
                     f">= {USABLE_FRAC_MIN}): {a['usable_pass']}; sign pass "
                     f"({a['sign_consistency_frac']:.2f} >= "
                     f"{SIGN_CONSISTENCY_MIN:.2f}): {a['sign_pass']}.\n")
        lines.append(f"- Per-pair (R5): {a['pairs_above_floor_mm_per_pair']}/"
                     f"{a['pairs_total']} pairs above the "
                     f"{FLOOR_MM_PER_PAIR} mm/pair floor; "
                     f"{a['pairs_above_ceiling_mm_per_pair']} above the "
                     f"{CEILING_MM_PER_PAIR} mm/pair ceiling.\n")
        lines.append(f"- Amplitude percentile (median over pre-collapse "
                     f"pairs): {t['amp_percentile_med']:.1f}; coherence "
                     f"percentile: {t['corr_percentile_med']:.1f}.\n")
        lines.append(f"- TRACK SUPPORTED (matched-disc path): "
                     f"{a['track_supported']}\n")
        ap = t["patch_primary"]
        lines.append(f"- Patch null, primary window: ring-relative cumulative "
                     f"{ap['disc_cum_ring_mm']:+.2f} mm over {ap['days']} d = "
                     f"{ap['rate_mm_per_day']:+.3f} mm/day = "
                     f"{ap['rate_mm_per_month']:+.2f} mm/month; "
                     f"robust z {ap['disc_cum_z']:+.2f}, "
                     f"|cum| percentile {ap['disc_cum_percentile_abs']:.1f}, "
                     f"patch p95 |cum| {ap['patch_cum_p95_abs_mm']:.2f} mm "
                     f"(n={ap['patch_cum_n']}).\n")
        lines.append(f"- Patch pass: {ap['patch_pass']}; floor pass: "
                     f"{ap['floor_pass']}; usable pass: {ap['usable_pass']}; "
                     f"sign pass ({ap['sign_consistency_frac']:.2f}): "
                     f"{ap['sign_pass']}; TRACK SUPPORTED (patch path): "
                     f"{ap['track_supported']}\n")
        lines.append(f"- Patch fake-event: cumulative "
                     f"{t['patch_fake_event']['disc_cum_ring_mm']:+.2f} mm, "
                     f"supported={t['patch_fake_event']['track_supported']} "
                     f"(must be False).\n")
        lines.append(f"- Fake-event ({t['fake_event']['label']}): cumulative "
                     f"{t['fake_event']['disc_cum_mm']:+.2f} mm, "
                     f"rate {t['fake_event']['rate_mm_per_month']:+.2f} "
                     f"mm/month, supported={t['fake_event']['track_supported']} "
                     f"(must be False).\n")
        lines.append(f"- ICIMOD-rate hits (>= {ICIMOD_PAIR_MM:.0f} mm/pair, "
                     f"coherent): {len(t['icimod_rate_hits'])}; "
                     f"decorrelated pairs: {t['decorrelated_pairs']}; "
                     f"phase cross-check max diff: "
                     f"{t['phase_check_max_diff_mm']:.3f} mm.\n")
    v = results["verdict"]
    lines.append(f"## VERDICT (operative path: {v['operative_path']}; "
                 f"disc path powered: {v['disc_path_powered']})\n\n"
                 f"- Supported on BOTH tracks: "
                 f"{v['supported_both_tracks']}\n")
    lines.append(f"- Supported descending only: "
                 f"{v['supported_descending_only']}; ascending only: "
                 f"{v['supported_ascending_only']}\n")
    lines.append(f"- Fake-event clean (NULL on both tracks, both paths): "
                 f"{v['fake_event_clean']} (must be True).\n")
    lines.append(f"- Disc path: both tracks {v['disc_path']['supported_both_tracks']} "
                 f"(desc {v['disc_path']['descending']}, asc "
                 f"{v['disc_path']['ascending']}; n controls "
                 f"{v['disc_path']['n_controls_descending']}/"
                 f"{v['disc_path']['n_controls_ascending']}).\n")
    lines.append(f"- Patch path: both tracks {v['patch_path']['supported_both_tracks']} "
                 f"(desc {v['patch_path']['descending']}, asc "
                 f"{v['patch_path']['ascending']}).\n")
    lines.append(f"\n{v['note']}\n")
    out_md = os.path.join(out_dir, "t7_summary.md")
    with open(out_md, "w") as fh:
        fh.write("\n".join(lines))
    print(f"wrote {out_md}")
    print(f"VERDICT supported_both_tracks={v['supported_both_tracks']}")
    return 0


# ---------------------------------------------------------------- CLI


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="T-7 full Sentinel-1 rock-disc extraction")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("verify-products",
                       help="check product zips vs the manifest")
    p.add_argument("--manifest", required=True)
    p.add_argument("--products-dir", required=True)

    p = sub.add_parser("gen-controls",
                       help="generate and freeze the 120 matched controls")
    p.add_argument("--track", required=True, choices=["descending", "ascending"])
    p.add_argument("--ref-zip", required=True,
                   help="reference product zip (only _inc_map.tif is read)")
    p.add_argument("--dem", required=True, nargs="+",
                   help="GLO-30 DEM tiles (e.g. E084 + E085)")
    p.add_argument("--rgi", required=True, help="RGI v7 shapefile")
    p.add_argument("--out", required=True)
    p.add_argument("--patches-out", default=None,
                   help="output JSON for the frozen patch list "
                        "(default: --out with 'controls' -> 'patches')")
    p.add_argument("--force", action="store_true",
                   help="overwrite an existing (frozen) controls file")

    p = sub.add_parser("extract", help="run the per-pair extraction")
    p.add_argument("--products-dir", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--controls-desc", required=True)
    p.add_argument("--controls-asc", required=True)
    p.add_argument("--patches-desc", required=True)
    p.add_argument("--patches-asc", required=True)
    p.add_argument("--dem", required=True, nargs="+",
                   help="GLO-30 DEM tiles (ring terrain: slope + ice)")
    p.add_argument("--rgi", required=True, help="RGI v7 shapefile")
    p.add_argument("--out-dir", required=True)

    args = ap.parse_args(argv)
    if args.cmd == "verify-products":
        return cmd_verify_products(args.manifest, args.products_dir)
    if args.cmd == "gen-controls":
        return cmd_gen_controls(args.track, args.ref_zip, args.dem,
                                args.rgi, args.out, args.force,
                                args.patches_out)
    if args.cmd == "extract":
        return cmd_extract(args.products_dir, args.manifest,
                           args.controls_desc, args.controls_asc,
                           args.patches_desc, args.patches_asc,
                           args.dem, args.rgi, args.out_dir)
    return 2


if __name__ == "__main__":
    sys.exit(main())
