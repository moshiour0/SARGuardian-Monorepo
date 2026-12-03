/**
 * Pre-filled exact polygons for the WKT input on the flagged-areas page.
 *
 * Two kinds, kept separate because their provenance is different:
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
 *   - The stable-ground controls: the real control polygons from
 *     docs/policies/langtang-stable-ground-control-proposed.geojson,
 *     copied verbatim from their aoi_wkt properties. The owner approved
 *     them on 2026-12-02 and they were run as calibration runs #17–19.
 *     Control 02 is the pre-fill: it flagged nothing in run #18 and
 *     holds no flagged polygon in run #16, so it is the cleanest stable
 *     ground on record. Control 01 is kept here too — it sits 1,128 m
 *     from the nearest scar edge and flagged one 11 px component in run
 *     #17, so it is stable ground with a known false positive.
 *
 * What each pre-fill measures in run #16 (checked locally against the
 * data file before this was written): the detachment box holds no flagged
 * polygon — the detachment is not covered, the nearest flagged edge is
 * 1.26 km away — so measuring it says "nothing measured here", plainly.
 * Control 02 likewise holds no flagged polygon. Control 01 holds one
 * invalid polygon (C011) with no velocity. None of the three gives a
 * reference rate; that is the honest result, not a failure of the input.
 */
import type { LonLat } from './flaggedAreaMath';

/** Published detachment point (Wang et al. 2026), longitude/latitude. */
export const DETACHMENT_POINT: LonLat = [85.5496, 28.2801];

/** 1 km square centred on DETACHMENT_POINT (±0.005° each way). */
export const DETACHMENT_AREA_WKT =
  'POLYGON((85.5446 28.2751, 85.5546 28.2751, 85.5546 28.2851, 85.5446 28.2851, 85.5446 28.2751))';

/** Verbatim from docs/policies/langtang-stable-ground-control-proposed.geojson. */
export const STABLE_GROUND_CONTROL_01_WKT =
  'POLYGON((85.541610 28.271190, 85.541610 28.268190, 85.538610 28.268190, 85.538610 28.265190, 85.529610 28.265190, 85.529610 28.262190, 85.532610 28.262190, 85.532610 28.259190, 85.535610 28.259190, 85.535610 28.253190, 85.532610 28.253190, 85.532610 28.244190, 85.535610 28.244190, 85.535610 28.250190, 85.544610 28.250190, 85.544610 28.253190, 85.547610 28.253190, 85.547610 28.259190, 85.550610 28.259190, 85.550610 28.265190, 85.547610 28.265190, 85.547610 28.268190, 85.544610 28.268190, 85.544610 28.271190, 85.541610 28.271190))';

/** Verbatim from docs/policies/langtang-stable-ground-control-proposed.geojson. */
export const STABLE_GROUND_CONTROL_02_WKT =
  'POLYGON((85.490610 28.328190, 85.490610 28.325190, 85.493610 28.325190, 85.493610 28.322190, 85.496610 28.322190, 85.496610 28.319190, 85.499610 28.319190, 85.499610 28.316190, 85.502610 28.316190, 85.502610 28.325190, 85.505610 28.325190, 85.505610 28.322190, 85.508610 28.322190, 85.508610 28.319190, 85.526610 28.319190, 85.526610 28.322190, 85.520610 28.322190, 85.520610 28.325190, 85.517610 28.325190, 85.517610 28.328190, 85.490610 28.328190))';
