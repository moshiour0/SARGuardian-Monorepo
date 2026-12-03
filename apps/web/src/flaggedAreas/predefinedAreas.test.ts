/**
 * Guards the pre-filled polygons. The WKT strings are copied by hand
 * (the detachment box from the published point, the controls verbatim
 * from the geojson), so these tests pin what they must be: parseable,
 * centred where they claim to be, and measuring what the page says they
 * measure in run #16. If a string is ever mistyped, this fails instead
 * of silently measuring the wrong ground.
 */
import { describe, expect, it } from 'vitest';
import rawData from '../data/langtangRun46733755242FlaggedAreas.json';
import {
  aggregateDrawnArea,
  pointInRing,
  type FlaggedAreasFile,
} from './flaggedAreaMath';
import {
  DETACHMENT_AREA_WKT,
  DETACHMENT_POINT,
  STABLE_GROUND_CONTROL_01_WKT,
  STABLE_GROUND_CONTROL_02_WKT,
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

  it('holds no flagged polygon in run #16 — the detachment is not covered', () => {
    const result = parseWktPolygon(DETACHMENT_AREA_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const aggregate = aggregateDrawnArea(data.polygons, result.ring);
    expect(aggregate.polygonCount).toBe(0);
    expect(aggregate.pooled).toBeNull();
  });
});

describe('stable-ground control pre-fills', () => {
  it('control 02 parses (20 corners) and holds no flagged polygon in run #16', () => {
    const result = parseWktPolygon(STABLE_GROUND_CONTROL_02_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toHaveLength(20);
    const aggregate = aggregateDrawnArea(data.polygons, result.ring);
    expect(aggregate.polygonCount).toBe(0);
    expect(aggregate.pooled).toBeNull();
  });

  it('control 01 parses (24 corners) and holds one invalid polygon, no velocity', () => {
    const result = parseWktPolygon(STABLE_GROUND_CONTROL_01_WKT);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toHaveLength(24);
    const aggregate = aggregateDrawnArea(data.polygons, result.ring);
    expect(aggregate.polygonCount).toBe(1);
    expect(aggregate.invalidPolygonCount).toBe(1);
    expect(aggregate.measuredPolygonCount).toBe(0);
    expect(aggregate.pooled).toBeNull();
  });
});

describe('pasted-polygon measurement flow', () => {
  it('a pasted box around a measured polygon returns its pooled rate', () => {
    // C013 (D048, home series) sits at 85.493004, 28.232985. A small box
    // around its centre must measure it with the same estimator the
    // hand-drawn area uses — this is the "paste valid WKT, rate shown"
    // half of the input flow, checked against the real run #16 data.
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
