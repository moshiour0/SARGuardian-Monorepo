/**
 * Pre-filled exact polygons for the WKT input on the flagged-areas page.
 *
 * Three kinds, kept separate because their provenance is different:
 *
 *   - The Langtang detachment area: the published detachment is a POINT,
 *     not a polygon. Wang et al. (2026) refine the detachment to 5,308 m
 *     at 28°16′48.36″ N, 85°32′58.57″ E — 28.2801° N, 85.5496° E — from
 *     221 Sentinel-2 scenes (doi:10.1007/s13753-026-00786-y; confirmed in
 *     the independent validation and the paper draft). The pre-fill is a
 *     1 km square drawn around that point (±0.005°: about 0.98 km
 *     east-west and 1.11 km north-south at this latitude, about 1.09 km²),
 *     so the exact detachment area can be measured. It is a defined box
 *     around the published point, not a scar outline from any paper, and
 *     the page says so. The published record disagrees on the detachment:
 *     elevations span 5,100–5,308 m (Misra et al. ≈5,100–5,200 m; Zhao et
 *     al. head-scarp 5,120 m; J. Indian Soc. Remote Sens. ≈5,130 m; Wang
 *     5,308 m), and Sah (2026) centres a 500 m disc at 28.2853° N,
 *     85.5252° E, about 2.4 km west of the Wang point. The Wang position
 *     is used because it is the most precise published position; the
 *     disagreement is recorded here and on the page, not hidden.
 *
 *   - The UNOSAT possible detachment: the mapped detachment outline, not
 *     a point and not a box drawn by us. Kutoğlu, Softa & Akgün (2026),
 *     "Differential Rock–Ice Deformation Before the 2026 Langtang Hazard
 *     Cascade, Nepal", Remote Sensing 18(21), 3727,
 *     doi:10.3390/rs18213727, sample the UNOSAT possible detachment (D)
 *     mapped by the United Nations Satellite Centre (UNOSAT product 4257,
 *     event geodatabase FL20260826NPL, Landsat-9, 26 August 2026) and
 *     report, for their final pre-event pair P4 — ascending 26 July–
 *     19 August with descending 23 July–16 August 2026, 24-day windows —
 *     median eastward displacement +24.85 mm and vertical displacement
 *     −19.03 mm inside D, relative to the 3–5 km exterior ring (28 paired
 *     pixels; at the product reference +67.73 and −6.36 mm). The paper
 *     publishes D as area 1.9568 km² with centroid 28.28913° N,
 *     85.52132° E. The WKT below is the exact outline from the public
 *     UNOSAT event geodatabase (layer
 *     UNOSAT_Landsat9_20260826_DetachmentZone, 34 vertices, rounded to 6
 *     decimal places, about 0.1 m), verified against the paper: recomputed
 *     area ≈1.960 km² and centroid 28.28913° N, 85.52132° E. UNOSAT
 *     mapping is preliminary and not field-validated, and the paper calls
 *     D the "possible detachment" — the page says both.
 *
 *   - The stable-ground controls: the real control polygons from
 *     docs/policies/langtang-stable-ground-control-proposed.geojson,
 *     copied verbatim from their aoi_wkt properties. The owner approved
 *     them on 2026-12-02 and they were run as calibration runs #17–19.
 *     Control 02 is the pre-fill: it flagged nothing in run #18 and
 *     holds no flagged polygon in run #16, so it is the cleanest stable
 *     ground on record. Control 01 is kept here too — it sits 1,128 m
 *     from the nearest scar edge and flagged one 11 px component in run
 *     #17, so it is an owner-designated control polygon with a known false positive,
 *     not independently verified stable ground.
 *
 * What each pre-fill measures in run #16 (checked locally against the
 * data file before this was written): the detachment box holds no flagged
 * polygon — the detachment is not covered, the nearest flagged edge is
 * 1.26 km away — so measuring it says "nothing measured here", plainly.
 * The UNOSAT detachment outline holds exactly one measured flagged area
 * (C023, 18 px) and returns a pooled 10.25 mm/day (95% interval 9.28 to
 * 11.23, 7 pairs) under both rules — the paper's +24.85/−19.03 mm are
 * component displacements over one 24-day window, a different quantity
 * measured a different way, so the two numbers are not expected to
 * match. Control 02 likewise holds no flagged polygon. Control 01 holds
 * one invalid polygon (C011) with no velocity. None of the others gives
 * a reference rate; that is the honest result, not a failure of the input.
 */
import type { LonLat } from './flaggedAreaMath';

/** Published detachment point (Wang et al. 2026), longitude/latitude. */
export const DETACHMENT_POINT: LonLat = [85.5496, 28.2801];

/** 1 km square centred on DETACHMENT_POINT (±0.005° each way). */
export const DETACHMENT_AREA_WKT =
  'POLYGON((85.5446 28.2751, 85.5546 28.2751, 85.5546 28.2851, 85.5446 28.2851, 85.5446 28.2751))';

/**
 * The exact UNOSAT possible-detachment outline (see the header comment):
 * 34 vertices from UNOSAT product 4257, rounded to 6 decimal places.
 */
export const UNOSAT_DETACHMENT_AREA_WKT =
  'POLYGON((85.528844 28.285397, 85.527317 28.285345, 85.526025 28.284932, 85.524851 28.284415, 85.524406 28.283891, 85.523368 28.283066, 85.522231 28.282932, 85.521334 28.282986, 85.519391 28.282191, 85.518634 28.283207, 85.516296 28.283399, 85.514283 28.283639, 85.512343 28.284821, 85.510878 28.286431, 85.511974 28.287473, 85.512992 28.288344, 85.513990 28.289378, 85.514812 28.290670, 85.515182 28.292336, 85.515591 28.293709, 85.516749 28.294392, 85.518334 28.295220, 85.520224 28.295762, 85.521651 28.295748, 85.523164 28.295798, 85.524915 28.295466, 85.526681 28.294848, 85.528360 28.294171, 85.529518 28.293422, 85.529777 28.291549, 85.529932 28.289657, 85.529812 28.286577, 85.529241 28.286010, 85.528844 28.285397))';

/** UNOSAT possible-detachment centroid, longitude/latitude (Kutoğlu et al. 2026). */
export const UNOSAT_DETACHMENT_CENTROID: LonLat = [85.52132, 28.28913];

/** Verbatim from docs/policies/langtang-stable-ground-control-proposed.geojson. */
export const STABLE_GROUND_CONTROL_01_WKT =
  'POLYGON((85.541610 28.271190, 85.541610 28.268190, 85.538610 28.268190, 85.538610 28.265190, 85.529610 28.265190, 85.529610 28.262190, 85.532610 28.262190, 85.532610 28.259190, 85.535610 28.259190, 85.535610 28.253190, 85.532610 28.253190, 85.532610 28.244190, 85.535610 28.244190, 85.535610 28.250190, 85.544610 28.250190, 85.544610 28.253190, 85.547610 28.253190, 85.547610 28.259190, 85.550610 28.259190, 85.550610 28.265190, 85.547610 28.265190, 85.547610 28.268190, 85.544610 28.268190, 85.544610 28.271190, 85.541610 28.271190))';

/** Verbatim from docs/policies/langtang-stable-ground-control-proposed.geojson. */
export const STABLE_GROUND_CONTROL_02_WKT =
  'POLYGON((85.490610 28.328190, 85.490610 28.325190, 85.493610 28.325190, 85.493610 28.322190, 85.496610 28.322190, 85.496610 28.319190, 85.499610 28.319190, 85.499610 28.316190, 85.502610 28.316190, 85.502610 28.325190, 85.505610 28.325190, 85.505610 28.322190, 85.508610 28.322190, 85.508610 28.319190, 85.526610 28.319190, 85.526610 28.322190, 85.520610 28.322190, 85.520610 28.325190, 85.517610 28.325190, 85.517610 28.328190, 85.490610 28.328190))';
