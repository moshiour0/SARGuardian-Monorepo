/**
 * Guards the pre-filled polygons. The WKT strings are copied by hand
 * (the detachment box from the published point, the controls verbatim
 * from the geojson), so these tests pin what they must be: parseable,
 * centred where they claim to be, and measuring what the page says they
 * measure in run #23. If a string is ever mistyped, this fails instead
 * of silently measuring the wrong ground.
 */
import { describe, expect, it } from 'vitest';
import rawData from '../data/langtangRun46733755242FlaggedAreas.json';
import {
  aggregateDrawnArea,
  pointInRing,
  visiblePolygons,
  type FlaggedAreasFile,
} from './flaggedAreaMath';
import {
  DETACHMENT_AREA_WKT,
  DETACHMENT_POINT,
  STABLE_GROUND_CONTROL_01_WKT,
  STABLE_GROUND_CONTROL_02_WKT,
  UNOSAT_DETACHMENT_AREA_WKT,
  UNOSAT_DETACHMENT_CENTROID,
} from './predefinedAreas';
import { parseWktPolygon } from './wktPolygon';

const data = rawData as unknown as FlaggedAreasFile;

describe('detachment pre-fill', () => {
  it('parses to a 1 km square centred on the published Wang point', () => {
    const result = parseWktPolygon(DETACHMENT_AREA_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toHaveLength(4);
    const lons = result.ring.map(([lon]) => lon);
    const lats = result.ring.map(([, lat]) => lat);
    const centreLon = (Math.min(...lons) + Math.max(...lons)) / 2;
    const centreLat = (Math.min(...lats) + Math.max(...lats)) / 2;
    expect(centreLon).toBeCloseTo(DETACHMENT_POINT[0], 6);
    expect(centreLat).toBeCloseTo(DETACHMENT_POINT[1], 6);
    // ±0.005° each way: about 0.98 km east-west, 1.11 km north-south.
    expect(Math.max(...lons) - Math.min(...lons)).toBeCloseTo(0.01, 6);
    expect(Math.max(...lats) - Math.min(...lats)).toBeCloseTo(0.01, 6);
    expect(pointInRing(DETACHMENT_POINT[0], DETACHMENT_POINT[1], result.ring)).toBe(true);
  });

  it('holds no flagged polygon in run #23 — the detachment is not covered', () => {
    const result = parseWktPolygon(DETACHMENT_AREA_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const aggregate = aggregateDrawnArea(data.polygons, result.ring);
    expect(aggregate.polygonCount).toBe(0);
    expect(aggregate.pooled).toBeNull();
  });
});

describe('stable-ground control pre-fills', () => {
  it('control 02 parses (20 corners) and holds no flagged polygon in run #23', () => {
    const result = parseWktPolygon(STABLE_GROUND_CONTROL_02_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toHaveLength(20);
    const aggregate = aggregateDrawnArea(data.polygons, result.ring);
    expect(aggregate.polygonCount).toBe(0);
    expect(aggregate.pooled).toBeNull();
  });

  it('control 01 parses (24 corners) and holds one measured polygon in run #23', () => {
    // Run #23 flags one area inside the control polygon: A098 C011
    // (centroid 85.547455 E, 28.263601 N) is measured, home rate
    // 117.56 mm/day. The control pre-fill therefore measures that
    // area — pooled 85.25 mm/day over its series — instead of
    // returning nothing. The control is not empty ground in this run.
    const result = parseWktPolygon(STABLE_GROUND_CONTROL_01_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toHaveLength(24);
    const aggregate = aggregateDrawnArea(data.polygons, result.ring);
    expect(aggregate.polygonCount).toBe(1);
    expect(aggregate.invalidPolygonCount).toBe(0);
    expect(aggregate.measuredPolygonCount).toBe(1);
    expect(aggregate.pooled).not.toBeNull();
    expect(aggregate.pooled?.rate_mm_day).toBeCloseTo(85.24629859428133, 6);
    expect(aggregate.pooled?.ci_95pct_mm_day[0]).toBeCloseTo(75.39082965686019, 2);
    expect(aggregate.pooled?.ci_95pct_mm_day[1]).toBeCloseTo(95.10176753170246, 2);
    expect(aggregate.pooled?.pair_count).toBe(6);
  });
});

describe('pasted-polygon measurement flow', () => {
  it('a pasted box around a measured polygon returns its pooled rate', () => {
    // C013 (D048, home series) sits at 85.493004, 28.232985. A small box
    // around its centre must measure it with the same estimator the
    // hand-drawn area uses — this is the "paste valid WKT, rate shown"
    // half of the input flow, checked against the real run #23 data.
    const result = parseWktPolygon(
      'POLYGON((85.488 28.228, 85.498 28.228, 85.498 28.238, 85.488 28.238, 85.488 28.228))',
    );
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const aggregate = aggregateDrawnArea(data.polygons, result.ring);
    expect(aggregate.measuredPolygonCount).toBeGreaterThanOrEqual(1);
    expect(aggregate.pooled).not.toBeNull();
    expect(aggregate.pooled?.pair_count).toBeGreaterThan(0);
  });

  it('an invalid paste produces no ring and therefore no measurement', () => {
    const result = parseWktPolygon('POLYGON((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.28))');
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('not closed');
  });
});

describe('UNOSAT possible-detachment pre-fill', () => {
  it('parses to the 33-corner outline from UNOSAT product 4257, centred where the paper says', () => {
    // The WKT is the exact outline from the public UNOSAT event
    // geodatabase (layer UNOSAT_Landsat9_20260826_DetachmentZone), rounded
    // to 6 decimal places. The paper publishes the area as 1.9568 km²
    // with centroid 28.28913° N, 85.52132° E; the outline must sit where
    // the paper says it sits, or the pre-fill measures the wrong ground.
    const result = parseWktPolygon(UNOSAT_DETACHMENT_AREA_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toHaveLength(33);
    const lons = result.ring.map(([lon]) => lon);
    const lats = result.ring.map(([, lat]) => lat);
    expect(Math.min(...lons)).toBeCloseTo(85.510878, 6);
    expect(Math.max(...lons)).toBeCloseTo(85.529932, 6);
    expect(Math.min(...lats)).toBeCloseTo(28.282191, 6);
    expect(Math.max(...lats)).toBeCloseTo(28.295798, 6);
    expect(pointInRing(UNOSAT_DETACHMENT_CENTROID[0], UNOSAT_DETACHMENT_CENTROID[1], result.ring)).toBe(true);
  });

  it('holds one measured area in run #23 and returns 10.25 mm/day under both rules', () => {
    // C023 (18 px, home rate 3.77 mm/day) is the only flagged polygon
    // whose centroid falls inside the detachment outline, and 18 px
    // survives the 12-pixel minimum, so the paper pre-fill gives the
    // same rate under both rules: pooled 10.25 mm/day, 95% interval 9.28
    // to 11.23, from 7 pairs (2 measured, 5 below the detect floor).
    for (const rule of ['12px', '10px'] as const) {
      const result = parseWktPolygon(UNOSAT_DETACHMENT_AREA_WKT);
      expect(result.ok).toBe(true);
      if (!result.ok) return;
      const aggregate = aggregateDrawnArea(visiblePolygons(data.polygons, rule), result.ring);
      expect(aggregate.polygonCount).toBe(1);
      expect(aggregate.measuredPolygonCount).toBe(1);
      expect(aggregate.invalidPolygonCount).toBe(0);
      expect(aggregate.pooled).not.toBeNull();
      expect(aggregate.pooled?.rate_mm_day).toBeCloseTo(10.25, 2);
      expect(aggregate.pooled?.ci_95pct_mm_day[0]).toBeCloseTo(9.28, 2);
      expect(aggregate.pooled?.ci_95pct_mm_day[1]).toBeCloseTo(11.23, 2);
      expect(aggregate.pooled?.pair_count).toBe(7);
      expect(aggregate.counts).toEqual({ measuredPairs: 2, belowFloorPairs: 5, noRatePairs: 4 });
    }
  });
});
