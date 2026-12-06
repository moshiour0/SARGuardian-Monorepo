#!/usr/bin/env python3
"""Unit tests for t7_extract.py — synthetic / known-answer checks only.

No real products, no network, no token. Run with the terrain-c009 venv:
  ~/workspace/sarguardian-work/terrain-c009/.venv/bin/python -m unittest test_t7_extract -v
"""

import base64
import json
import math
import os
import tempfile
import unittest
import zipfile

import numpy as np

import t7_extract as te


def _synthetic_product(tmpdir, disc_los=0.012, bg_los=0.0,
                       nodata_block=False, noise_mm=0.0, seed=0,
                       zip_name=None):
    """Write a small synthetic HyP3-like product zip. Returns the zip path.

    Grid: 200x200 px, 40 m, UTM 45N, centred on the disc centre.
    LOS is disc_los inside the 500 m disc and bg_los outside it (a
    localised signal on a stable background); unwrapped phase is set
    consistent with LOS everywhere. Bands: los (m), unw (rad), corr, amp,
    inc. noise_mm: optional per-pixel Gaussian LOS noise (mm, fixed seed);
    the phase is computed from the noisy LOS so the cross-check stays
    consistent. zip_name: override the zip filename (needed when several
    products share one directory).
    """
    import rasterio
    from rasterio.transform import Affine
    from rasterio.crs import CRS

    cx, cy = 354848.86740625824, 3128886.741174669  # disc centre, UTM 45N
    transform = Affine(40.0, 0.0, cx - 100 * 40.0,
                       0.0, -40.0, cy + 100 * 40.0)
    shape = (200, 200)
    base = "SYNTH_20260625T001840_20260707T001841_VVP012_INT40_G_ueF_TEST"
    los = np.full(shape, bg_los, dtype=np.float32)
    dmask, (r0, c0) = te.disc_window_mask(
        shape, transform, te.DISC_LON, te.DISC_LAT, 500.0, "EPSG:32645")
    los[r0:r0 + dmask.shape[0], c0:c0 + dmask.shape[1]][dmask] = disc_los
    if noise_mm:
        rng = np.random.default_rng(seed)
        los = (los + rng.normal(0.0, noise_mm / 1000.0, shape)
               .astype(np.float32)).astype(np.float32)
    unw = (-los * 4 * math.pi / te.LAMBDA_M).astype(np.float32)
    corr = np.full(shape, 0.9, dtype=np.float32)
    amp = np.full(shape, 0.5, dtype=np.float32)
    inc = np.full(shape, 0.6, dtype=np.float32)
    nodata = None
    if nodata_block:
        # 5x5 nodata block centred on the disc centre (pixel 100,100)
        los[98:103, 98:103] = -9999.0
        unw[98:103, 98:103] = 0.0
        nodata = -9999.0
    bands = {"los_disp": los, "unw_phase": unw, "corr": corr, "amp": amp,
             "inc_map": inc}
    zpath = os.path.join(tmpdir, zip_name or (base + ".zip"))
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for suffix, arr in bands.items():
            fname = f"{base}_{suffix}.tif"
            fpath = os.path.join(tmpdir, fname)
            prof = {"driver": "GTiff", "dtype": "float32", "count": 1,
                    "width": shape[1], "height": shape[0],
                    "crs": CRS.from_epsg(32645), "transform": transform}
            if suffix == "los_disp" and nodata is not None:
                prof["nodata"] = nodata
            with rasterio.open(fpath, "w", **prof) as dst:
                dst.write(arr, 1)
            zf.write(fpath, arcname=fname)
    return zpath


def _controls_utm(offsets_m):
    """Control dicts (lon/lat) at UTM offsets from the disc centre."""
    from rasterio.warp import transform as wt
    cx, cy = 354848.86740625824, 3128886.741174669
    out = []
    for dx, dy in offsets_m:
        lon, lat = wt("EPSG:32645", "EPSG:4326", [cx + dx], [cy + dy])
        out.append({"lon": float(lon[0]), "lat": float(lat[0])})
    return out


class TestPureHelpers(unittest.TestCase):
    def test_los_from_phase_sign(self):
        # phase -2.718 rad -> LOS +12 mm (towards sensor)
        ph = -0.012 * 4 * math.pi / te.LAMBDA_M
        self.assertAlmostEqual(te.los_from_phase_mm(np.array([ph]))[0],
                               12.0, places=6)
        self.assertAlmostEqual(te.los_from_phase_mm(np.array([-ph]))[0],
                               -12.0, places=6)

    def test_parse_pair_dates(self):
        d0, d1 = te.parse_pair_dates("T7-D19-20260625-20260707")
        self.assertEqual((d0.year, d0.month, d0.day), (2026, 6, 25))
        self.assertEqual((d1.year, d1.month, d1.day), (2026, 7, 7))

    def test_circ_deg(self):
        self.assertAlmostEqual(te.circ_deg(10, 350), 20.0)
        self.assertAlmostEqual(te.circ_deg(220, 100), 120.0)
        self.assertAlmostEqual(te.circ_deg(0, 0), 0.0)

    def test_expected_downslope_sign(self):
        # Disc aspect 320 deg (NW, R13-corrected), slope 49 deg, 35 deg
        # incidence. Hand-computed: descending -> -0.19 (away), ascending
        # -> -0.74 (away). Signs negative on BOTH tracks.
        inc = math.radians(35.0)
        self.assertEqual(te.expected_downslope_los_sign(192.9, inc), -1)
        self.assertEqual(te.expected_downslope_los_sign(347.1, inc), -1)
        self.assertAlmostEqual(
            te.los_sensitivity_downslope(192.9, inc), 0.19, delta=0.02)
        self.assertAlmostEqual(
            te.los_sensitivity_downslope(347.1, inc), 0.74, delta=0.02)

    def test_disc_aspect_is_true_downslope(self):
        # R13: the disc's TRUE downslope aspect is 320 deg (NW). Track 3
        # printed 220 deg from a doubly-mirrored aspect computation.
        # This test guards the correction against regression.
        self.assertEqual(te.DISC_ASPECT_DEG, 320.0)

    def test_percentile_of(self):
        dist = [1.0, 2.0, 3.0, 4.0, 5.0]
        self.assertAlmostEqual(te.percentile_of(3.0, dist), 60.0)
        self.assertAlmostEqual(te.percentile_of(5.0, dist), 100.0)
        self.assertAlmostEqual(te.percentile_of(0.5, dist), 0.0)

    def test_greedy_select(self):
        pts = [(0.0, 0.0, "a"), (500.0, 0.0, "b"), (2000.0, 0.0, "c"),
               (2500.0, 0.0, "d"), (5000.0, 0.0, "e")]
        got = te.greedy_select(pts, 3, (1000.0, 500.0))
        self.assertEqual(got, ["a", "c", "e"])
        # determinism: same input -> same output
        self.assertEqual(te.greedy_select(pts, 3, (1000.0, 500.0)), got)
        # relaxation: with only 500 m separation, b and d also fit
        got2 = te.greedy_select(pts, 5, (1000.0, 500.0))
        self.assertEqual(got2, ["a", "c", "e", "b", "d"])


class TestGeometry(unittest.TestCase):
    def test_disc_window_mask_cell_centre(self):
        import rasterio
        from rasterio.transform import Affine
        from rasterio.crs import CRS
        # brute-force check on a small grid
        transform = Affine(40.0, 0.0, 354848.86740625824 - 100 * 40.0,
                           0.0, -40.0, 3128886.741174669 + 100 * 40.0)
        mask, (r0, c0) = te.disc_window_mask(
            (200, 200), transform, te.DISC_LON, te.DISC_LAT, 500.0,
            "EPSG:32645")
        # brute force over the same window
        cx, cy = 354848.86740625824, 3128886.741174669
        expect = np.zeros_like(mask)
        for i in range(mask.shape[0]):
            for j in range(mask.shape[1]):
                x = transform.c + transform.a * (c0 + j + 0.5)
                y = transform.f + transform.e * (r0 + i + 0.5)
                expect[i, j] = (x - cx) ** 2 + (y - cy) ** 2 <= 500.0 ** 2
        self.assertTrue(np.array_equal(mask, expect))
        # ~pi*500^2/1600 px at 40 m posting
        self.assertGreater(int(mask.sum()), 400)
        self.assertLess(int(mask.sum()), 600)

    def test_slope_aspect_plane(self):
        # Georeferenced north-up planes: rows increase SOUTHWARD, columns
        # increase EASTWARD (transform.e < 0). This is the convention real
        # rasters use; a naive row-index-as-northing test gets aspect
        # mirrored north-south (the Track 3 error, R13).
        rows, cols = 100, 100
        northing = 3200000.0 - 30.0 * (np.arange(rows)[:, None] + 0.5)
        easting = 500000.0 + 30.0 * (np.arange(cols)[None, :] + 0.5)
        # plane rising to the NORTH: downslope SOUTH, aspect 180
        elev = 1000.0 + 0.5 * northing + 0.0 * easting
        slope, aspect = te.slope_aspect(elev, 30.0)
        self.assertAlmostEqual(np.nanmedian(slope),
                               math.degrees(math.atan(0.5)), places=2)
        self.assertAlmostEqual(np.nanmedian(aspect), 180.0, places=2)
        # plane rising to the EAST: downslope WEST, aspect 270
        elev2 = 1000.0 + 0.5 * easting + 0.0 * northing
        slope2, aspect2 = te.slope_aspect(elev2, 30.0)
        self.assertAlmostEqual(np.nanmedian(slope2),
                               math.degrees(math.atan(0.5)), places=2)
        self.assertAlmostEqual(np.nanmedian(aspect2), 270.0, places=2)
        # plane rising to the SOUTH-EAST (gradient +E, +S): downslope NW
        elev3 = 1000.0 + 0.5 * easting - 0.5 * northing
        _, aspect3 = te.slope_aspect(elev3, 30.0)
        self.assertAlmostEqual(np.nanmedian(aspect3), 315.0, places=1)


class TestProductIO(unittest.TestCase):
    def test_vsizip_read(self):
        with tempfile.TemporaryDirectory() as td:
            zp = _synthetic_product(td)
            arr, prof, nodata = te.read_band(zp, "_los_disp.tif")
            self.assertEqual(arr.shape, (200, 200))
            self.assertAlmostEqual(float(arr[100, 100]), 0.012, places=6)
            self.assertEqual(str(prof["crs"]), "EPSG:32645")


class TestExtractPair(unittest.TestCase):
    def _job(self):
        return {"job_name": "T7-D19-20260625-20260707", "track": "descending",
                "pair_class": "pre-collapse"}

    def test_known_rate_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            zp = _synthetic_product(td, disc_los=0.012, bg_los=0.0)
            ctrls = _controls_utm([(2000, 0), (0, 2000), (-2000, 0)])
            rec = te.extract_pair(zp, self._job(), ctrls)
            self.assertAlmostEqual(rec["disc"]["los_med_mm"], 12.0, places=3)
            # controls sit on the 0 background, so ref = 0 and rel = 12 mm
            self.assertAlmostEqual(rec["disc"]["los_rel_mm"], 12.0, places=3)
            self.assertAlmostEqual(rec["disc"]["rate_mm_per_day"], 1.0,
                                   places=3)
            self.assertAlmostEqual(rec["disc"]["phase_check_diff_mm"], 0.0,
                                   places=3)
            self.assertGreater(rec["disc"]["frac_usable"], 0.99)

    def test_rereferencing_cancels_common_offset(self):
        # +50 mm everywhere (disc 62, background 50): relative disc unchanged
        with tempfile.TemporaryDirectory() as td:
            zp = _synthetic_product(td, disc_los=0.062, bg_los=0.05)
            ctrls = _controls_utm([(2000, 0), (0, 2000), (-2000, 0)])
            rec = te.extract_pair(zp, self._job(), ctrls)
            self.assertAlmostEqual(rec["disc"]["los_med_mm"], 62.0, places=3)
            self.assertAlmostEqual(rec["disc"]["los_rel_mm"], 12.0, places=3)
            self.assertAlmostEqual(rec["controls"]["ref_mm"], 50.0, places=3)

    def test_nodata_holes_excluded(self):
        with tempfile.TemporaryDirectory() as td:
            zp = _synthetic_product(td, disc_los=0.012, bg_los=0.0,
                                    nodata_block=True)
            ctrls = _controls_utm([(2000, 0), (0, 2000), (-2000, 0)])
            rec = te.extract_pair(zp, self._job(), ctrls)
            # 25 nodata px out of ~491 disc px
            self.assertLess(rec["disc"]["frac_usable"], 0.99)
            self.assertGreater(rec["disc"]["frac_usable"], 0.90)
            self.assertAlmostEqual(rec["disc"]["los_med_mm"], 12.0, places=3)


def _fake_record(job_name, track, pair_class, rel_mm, frac=1.0,
                 ctrl_rel=None):
    d0, d1 = te.parse_pair_dates(job_name)
    # usable mask: exactly n_disc_px True bits (the disc pixels), rest False
    _bits = np.zeros(25 * 25, dtype=bool)
    _bits[:491] = True
    return {
        "job_name": job_name, "track": track, "pair_class": pair_class,
        "ref_date": d0.isoformat(), "sec_date": d1.isoformat(),
        "dt_days": (d1 - d0).days,
        "disc": {"n_disc_px": 491, "n_usable_px": int(491 * frac),
                 "frac_usable": frac, "los_med_mm": rel_mm,
                 "los_rel_mm": rel_mm,
                 "usable_mask_b64": base64.b64encode(
                     np.packbits(_bits).tobytes()
                 ).decode("ascii"),
                 "usable_window": [88, 88, 25, 25],
                 "usable_mask_nbits": 25 * 25},
        "controls": {"rel_mm": ctrl_rel if ctrl_rel is not None else
                     [0.0, 0.0, 0.0]},
    }


class TestAggregation(unittest.TestCase):
    def test_cumulative_and_rates(self):
        recs = [
            _fake_record("T7-D19-20260707-20260719", "descending",
                         "pre-collapse", 3.0, ctrl_rel=[0.0, 1.0, -1.0]),
            _fake_record("T7-D19-20260719-20260731", "descending",
                         "pre-collapse", 4.0, ctrl_rel=[0.5, -0.5, 0.0]),
        ]
        a = te.cumulative_assessment(recs, 3, "test window")
        self.assertAlmostEqual(a["disc_cum_mm"], 7.0)
        self.assertEqual(a["days"], 24)
        self.assertAlmostEqual(a["rate_mm_per_day"], 7.0 / 24)
        self.assertAlmostEqual(a["rate_mm_per_month"], 7.0 / 24 * 30.44)
        # control cumulatives: 0.5, 0.5, -1.0 -> p95 |.| = 0.95
        self.assertAlmostEqual(a["control_cum_p95_abs_mm"], 0.95, places=2)
        self.assertTrue(a["floor_pass"] is False)  # 8.9 mm/month < 13
        self.assertTrue(a["control_pass_mag"])     # 7.0 > 0.95
        self.assertTrue(a["usable_pass"])          # frac 1.0
        self.assertTrue(a["sign_pass"])            # both pairs positive
        self.assertAlmostEqual(a["frac_usable_intersected"], 1.0)
        self.assertFalse(a["frac_intersected_estimated"])

    def test_event_pair_excluded_from_primary(self):
        # a huge event-pair value must not enter the primary cumulative
        pre = [
            _fake_record("T7-D19-20260707-20260719", "descending",
                         "pre-collapse", 3.0, ctrl_rel=[0.0, 0.0, 0.0]),
            _fake_record("T7-D19-20260719-20260731", "descending",
                         "pre-collapse", 4.0, ctrl_rel=[0.0, 0.0, 0.0]),
        ]
        event = _fake_record("T7-D19-20260824-20260905", "descending",
                             "event-spanning", 500.0,
                             ctrl_rel=[0.0, 0.0, 0.0])
        all_recs = pre + [event]
        prim = [r for r in all_recs if r["pair_class"] == "pre-collapse"
                and te.PRIMARY_START <= te.date.fromisoformat(r["ref_date"])
                and te.date.fromisoformat(r["sec_date"]) <= te.PRIMARY_END]
        self.assertEqual([r["job_name"] for r in prim],
                         ["T7-D19-20260707-20260719",
                          "T7-D19-20260719-20260731"])
        a = te.cumulative_assessment(prim, 3, "primary")
        self.assertAlmostEqual(a["disc_cum_mm"], 7.0)

    def test_intersected_frac_and(self):
        # two pairs: pair 1 all usable, pair 2 half usable -> intersected 0.5
        r1 = _fake_record("T7-D19-20260707-20260719", "descending",
                          "pre-collapse", 3.0)
        r2 = _fake_record("T7-D19-20260719-20260731", "descending",
                          "pre-collapse", 4.0)
        bits = np.zeros(25 * 25, dtype=bool)
        bits[:491] = True
        bits[:491:2] = False  # half of the disc pixels unusable in pair 2
        r2["disc"]["usable_mask_b64"] = base64.b64encode(
            np.packbits(bits).tobytes()).decode("ascii")
        r2["disc"]["frac_usable"] = 0.5
        frac, est = te._intersected_frac([r1, r2])
        self.assertAlmostEqual(frac, 0.5, delta=0.01)
        self.assertFalse(est)


def _flat_terrain():
    """Slope 50 deg everywhere, no ice — same grid as the synthetic product.

    Sampling the DEM grids is then the identity, so ring geometry is the
    only thing under test.
    """
    from rasterio.transform import Affine
    cx, cy = 354848.86740625824, 3128886.741174669
    transform = Affine(40.0, 0.0, cx - 100 * 40.0,
                       0.0, -40.0, cy + 100 * 40.0)
    return {"slope": np.full((200, 200), 50.0),
            "ice": np.zeros((200, 200), dtype=bool),
            "dem_transform": transform, "dem_crs": "EPSG:32645"}


class TestPatchRings(unittest.TestCase):
    def _arrays(self, tmpdir, disc_los=0.012, bg_los=0.0):
        zp = _synthetic_product(tmpdir, disc_los=disc_los, bg_los=bg_los)
        bands, masks, prof = te.read_pair_bands(zp)
        usable = (masks["los"] & masks["corr"] & masks["inc"]
                  & (np.degrees(bands["inc"]) <= te.LIA_MAX_DEG))
        return bands, usable, prof["transform"], prof["crs"]

    def test_ring_stats_uniform_field(self):
        # uniform 12 mm everywhere: any ring median is 12 mm
        with tempfile.TemporaryDirectory() as td:
            bands, usable, tr, crs = self._arrays(td, disc_los=0.012,
                                                  bg_los=0.012)
            terr = _flat_terrain()
            med, n = te.ring_stats(
                bands["los"], usable, tr, crs, terr["slope"], terr["ice"],
                terr["dem_transform"], terr["dem_crs"],
                te.DISC_LON, te.DISC_LAT, te.DISC_RING_IN_M,
                te.DISC_RING_OUT_M)
            self.assertAlmostEqual(med, 12.0, places=3)
            # annulus 700-1300 m at 40 m: pi*(32.5^2-17.5^2) ~ 2356 px
            self.assertGreater(n, 2000)
            self.assertLess(n, 2600)

    def test_patch_stats_known_answer(self):
        # 12 mm disc on 0 background
        with tempfile.TemporaryDirectory() as td:
            bands, usable, tr, crs = self._arrays(td)
            terr = _flat_terrain()
            bg = _controls_utm([(2000, 0)])[0]   # background patch
            st = te.patch_stats(
                bands["los"], bands["corr"], usable, tr, crs,
                terr["slope"], terr["ice"], terr["dem_transform"],
                terr["dem_crs"], bg["lon"], bg["lat"])
            self.assertAlmostEqual(st["patch_med_mm"], 0.0, places=3)
            self.assertAlmostEqual(st["ring_med_mm"], 0.0, places=3)
            self.assertAlmostEqual(st["rel_mm"], 0.0, places=3)
            self.assertEqual(st["n_usable_px"], 49)
            centre = _controls_utm([(0, 0)])[0]  # patch on the disc centre
            st = te.patch_stats(
                bands["los"], bands["corr"], usable, tr, crs,
                terr["slope"], terr["ice"], terr["dem_transform"],
                terr["dem_crs"], centre["lon"], centre["lat"])
            self.assertAlmostEqual(st["patch_med_mm"], 12.0, places=3)
            # ring 340-940 m around the disc centre is 82% background,
            # so its median is the background 0
            self.assertAlmostEqual(st["ring_med_mm"], 0.0, places=3)
            self.assertAlmostEqual(st["rel_mm"], 12.0, places=3)

    def test_extract_pair_with_patches(self):
        with tempfile.TemporaryDirectory() as td:
            zp = _synthetic_product(td, disc_los=0.012, bg_los=0.0)
            job = {"job_name": "T7-D19-20260625-20260707",
                   "track": "descending", "pair_class": "pre-collapse"}
            ctrls = _controls_utm([(2000, 0), (0, 2000), (-2000, 0)])
            patches = _controls_utm([(2000, 0), (0, 0), (-2000, 2000)])
            rec = te.extract_pair(zp, job, ctrls, patches, _flat_terrain())
            # disc ring (700-1300 m) is entirely off the disc: ring 0
            self.assertAlmostEqual(rec["disc"]["ring_med_mm"], 0.0, places=3)
            self.assertAlmostEqual(rec["disc"]["los_rel_ring_mm"], 12.0,
                                   places=3)
            self.assertAlmostEqual(rec["disc"]["rate_ring_mm_per_day"], 1.0,
                                   places=3)
            p = rec["patches"]
            self.assertEqual(p["n_total"], 3)
            self.assertEqual(p["n_used"], 3)
            self.assertAlmostEqual(p["rel_mm"][0], 0.0, places=3)
            self.assertAlmostEqual(p["rel_mm"][1], 12.0, places=3)
            self.assertAlmostEqual(p["rel_mm"][2], 0.0, places=3)
            # null [12, 0, 0]: p95 |.| = 10.8 by linear interpolation
            self.assertAlmostEqual(p["null_p95_abs_mm"], 10.8, places=1)
            self.assertAlmostEqual(p["disc_ring_percentile_abs"], 100.0,
                                   places=1)
            # MAD of [12, 0, 0] is 0, so the robust z is undefined (NaN)
            self.assertTrue(math.isnan(p["disc_ring_z"]))


def _fake_patch_record(job_name, track, pair_class, ring_rel_mm,
                       patch_rel, frac=1.0):
    rec = _fake_record(job_name, track, pair_class, ring_rel_mm, frac=frac)
    rec["disc"]["los_rel_ring_mm"] = ring_rel_mm
    rec["patches"] = {"n_total": len(patch_rel), "n_used": len(patch_rel),
                      "rel_mm": list(patch_rel)}
    return rec


class TestPatchAggregation(unittest.TestCase):
    def test_cumulative_patch_known_answer(self):
        recs = [
            _fake_patch_record("T7-D19-20260707-20260719", "descending",
                               "pre-collapse", 7.0, [0.0, 1.0, -1.0]),
            _fake_patch_record("T7-D19-20260719-20260731", "descending",
                               "pre-collapse", 7.0, [0.0, 1.0, -1.0]),
        ]
        a = te.cumulative_patch_assessment(recs, "test window")
        self.assertAlmostEqual(a["disc_cum_ring_mm"], 14.0)
        self.assertEqual(a["days"], 24)
        self.assertAlmostEqual(a["rate_mm_per_month"], 14.0 / 24 * 30.44)
        # patch cumulatives [0, 2, -2]: p95 |.| = 2.0 (linear interpolation
        # over sorted [0, 2, 2] at index 1.9)
        self.assertEqual(a["patch_cum_n"], 3)
        self.assertAlmostEqual(a["patch_cum_p95_abs_mm"], 2.0, places=2)
        # z = (14 - 0) / (1.4826 * 2) = 4.72
        self.assertAlmostEqual(a["disc_cum_z"], 4.72, places=2)
        self.assertTrue(a["floor_pass"])       # 17.75 mm/month > 13
        self.assertTrue(a["patch_pass"])       # 14 > 1.9 and |z| > 2
        self.assertTrue(a["usable_pass"])
        self.assertTrue(a["sign_pass"])

    def test_patch_dropped_if_unusable_in_one_pair(self):
        recs = [
            _fake_patch_record("T7-D19-20260707-20260719", "descending",
                               "pre-collapse", 7.0, [0.0, 1.0, -1.0]),
            _fake_patch_record("T7-D19-20260719-20260731", "descending",
                               "pre-collapse", 7.0, [0.0, None, -1.0]),
        ]
        a = te.cumulative_patch_assessment(recs, "test window")
        # patch 1 (rel 1.0 then None) drops out of the cumulative null
        self.assertEqual(a["patch_cum_n"], 2)
        self.assertAlmostEqual(a["disc_cum_ring_mm"], 14.0)


class TestEndToEnd(unittest.TestCase):
    """Synthetic end-to-end test of cmd_extract + verdict assembly (N8).

    Builds all 11 products synthetically (real job names/filenames from
    the manifest, fake sha256 values computed from the written files),
    with a known signal: the disc is quiet (0 mm/pair) in the first pair
    of each track and moves -20 mm/pair (downslope LOS, negative on both
    tracks) in every later pair, on a 1 mm-noise background. Known
    answers: primary cumulative -80 mm descending (4 pairs x -20) and
    -60 mm ascending (3 pairs x -20); fake-event cumulative -40 mm on
    both tracks (2 moving pairs each). NOTE: the fake-event comes out
    SUPPORTED here — that is the correct behaviour for a 7 Jul onset,
    because the fake-event window (to 31 Jul / 4 Aug) overlaps the
    primary window. The pre-registered "fake-event must be NULL" is a
    science check for the real run (it assumes onset after the cutoff),
    not a code invariant; this test asserts the fake-event VALUE, not
    its verdict. Takes ~30-60 s (real DEM/RGI build); skipped if the
    real manifest, DEM or RGI files are absent.
    """

    MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "manifest", "t7-hyp3-manifest.json")
    DEM = ["/home/hatch/workspace/sarguardian-work/terrain-c009/"
           "Copernicus_DSM_COG_30_N28_00_E084_00_DEM.tif",
           "/home/hatch/workspace/sarguardian-work/terrain-c009/"
           "Copernicus_DSM_COG_30_N28_00_E085_00_DEM.tif"]
    RGI = ("/home/hatch/workspace/sarguardian-work/langtang-glacier-chance/"
           "rgi15/RGI2000-v7.0-G-15_south_asia_east.shp")

    def test_full_pipeline_known_answer(self):
        if not os.path.exists(self.MANIFEST):
            self.skipTest("real manifest not present")
        for p in self.DEM + [self.RGI]:
            if not os.path.exists(p):
                self.skipTest(f"missing terrain input: {p}")
        with open(self.MANIFEST) as fh:
            real = json.load(fh)
        with tempfile.TemporaryDirectory() as td:
            products = os.path.join(td, "products")
            os.makedirs(products)
            fake_jobs = []
            for job in real["jobs"]:
                fname = job["files"][0]["filename"]
                # quiet first pair of each track, -20 mm/pair after
                first = job["job_name"] in (
                    "T7-D19-20260625-20260707", "T7-A85-20260629-20260711")
                disc_los = 0.0 if first else -0.020
                zp = _synthetic_product(
                    products, disc_los=disc_los, bg_los=0.0,
                    noise_mm=1.0, seed=7, zip_name=fname)
                fake_jobs.append({
                    "job_name": job["job_name"], "track": job["track"],
                    "pair_class": job["pair_class"],
                    "files": [{"filename": fname,
                               "size": os.path.getsize(zp),
                               "sha256": te.sha256_file(zp)}]})
            fake_manifest = os.path.join(td, "manifest.json")
            with open(fake_manifest, "w") as fh:
                json.dump({"jobs": fake_jobs}, fh)
            ctrls = _controls_utm([(2000, 0), (0, 2000), (-2000, 0)])
            patches = _controls_utm([(2000, 0), (0, 2000), (-2000, 0),
                                     (0, -2000), (0, 0)])
            cdesc = os.path.join(td, "controls_descending.json")
            casc = os.path.join(td, "controls_ascending.json")
            pdesc = os.path.join(td, "patches_descending.json")
            pasc = os.path.join(td, "patches_ascending.json")
            for path, track, items, key in (
                    (cdesc, "descending", ctrls, "controls"),
                    (casc, "ascending", ctrls, "controls"),
                    (pdesc, "descending", patches, "patches"),
                    (pasc, "ascending", patches, "patches")):
                with open(path, "w") as fh:
                    json.dump({"track": track, key: items}, fh)
            out_dir = os.path.join(td, "results")
            rc = te.cmd_extract(products, fake_manifest, cdesc, casc,
                                pdesc, pasc, self.DEM, self.RGI, out_dir)
            self.assertEqual(rc, 0)
            with open(os.path.join(out_dir, "t7_results.json")) as fh:
                res = json.load(fh)
            # operative path is the patch null (3 controls < 30)
            self.assertEqual(res["verdict"]["operative_path"],
                             "random-patch null")
            self.assertFalse(res["verdict"]["disc_path_powered"])
            self.assertTrue(res["verdict"]["supported_both_tracks"])
            for track, cum in (("descending", -80.0), ("ascending", -60.0)):
                t = res["tracks"][track]
                self.assertTrue(t["primary"]["track_supported"])
                self.assertTrue(t["patch_primary"]["track_supported"])
                self.assertAlmostEqual(t["primary"]["disc_cum_mm"], cum,
                                       delta=1.0)
                self.assertAlmostEqual(t["patch_primary"]["disc_cum_ring_mm"],
                                       cum, delta=1.0)
                self.assertEqual(t["patch_primary"]["patch_cum_n"], 5)
                self.assertLess(t["phase_check_max_diff_mm"], 1.0)
                # fake-event VALUE is a known answer (-40 mm, 2 moving
                # pairs); its verdict is True for a 7 Jul onset (see
                # class docstring) — assert the value, not the verdict
                self.assertAlmostEqual(t["fake_event"]["disc_cum_mm"], -40.0,
                                       delta=1.0)
            # event-spanning pairs are excluded from the primary windows
            self.assertEqual(
                res["tracks"]["descending"]["primary"]["pairs_used"],
                ["T7-D19-20260707-20260719", "T7-D19-20260719-20260731",
                 "T7-D19-20260731-20260812", "T7-D19-20260812-20260824"])
            self.assertEqual(
                res["tracks"]["ascending"]["primary"]["pairs_used"],
                ["T7-A85-20260711-20260723", "T7-A85-20260723-20260804",
                 "T7-A85-20260804-20260816"])
            self.assertEqual(
                len(res["tracks"]["descending"]["event_spanning"]), 1)
            self.assertEqual(
                len(res["tracks"]["ascending"]["event_spanning"]), 1)


if __name__ == "__main__":
    unittest.main()
