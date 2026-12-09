import { describe, expect, it } from 'vitest';
import rawData from '../data/langtangRun47095445346FlaggedAreas.json';
import {
  DEFAULT_FLAGGING_RULE,
  FLAGGING_RULES,
  adoptedTargetAfterRuleChange,
  adoptTargetRing,
  adoptionBlockedReason,
  aggregateDrawnArea,
  canAdoptAsTarget,
  collectMeasuredPairRates,
  countsLine,
  formatCmYear,
  formatRate,
  formatWindow,
  geometryRings,
  homeSeriesPooled,
  intervalExcludesZero,
  isImplausibleRate,
  isSingleRingGeometry,
  mmDayToCmYear,
  pointInRing,
  polygonsInDrawnArea,
  poolIntervalRates,
  relativeMovement,
  resolveFlaggedClick,
  ruleCounts,
  verdictForDrawnArea,
  visiblePolygons,
  type AreaAggregate,
  type FlaggedAreasFile,
  type FlaggedPolygonRecord,
  type LonLat,
} from './flaggedAreaMath';

const run23 = rawData as unknown as FlaggedAreasFile;

function testPolygon(
  candidateId: string,
  centroid: { lon: number; lat: number },
  pairs: Array<{ status: string; rate?: number; se?: number }>,
  status: 'MEASURED' | 'INVALID_FLAGGED_POLYGON' = 'MEASURED',
  geometry?: FlaggedPolygonRecord['geometry'],
  pixelsApprox: number = 10,
): FlaggedPolygonRecord {
  return {
    candidate_id: candidateId,
    series_id: status === 'MEASURED' ? `GOFF_PR_P05023_TEST_${candidateId}` : null,
    status,
    error: status === 'INVALID_FLAGGED_POLYGON' ? 'FLAGGED_POLYGON_MUST_HAVE_EXACTLY_ONE_RING' : null,
    geometry: geometry ?? {
      type: 'Polygon',
      coordinates: [[
        [centroid.lon - 0.001, centroid.lat - 0.001],
        [centroid.lon + 0.001, centroid.lat - 0.001],
        [centroid.lon + 0.001, centroid.lat + 0.001],
        [centroid.lon - 0.001, centroid.lat + 0.001],
        [centroid.lon - 0.001, centroid.lat - 0.001],
      ]],
    },
    centroid,
    area_km2: 0.05,
    pixels_approx: pixelsApprox,
    pairs_with_candidate: 2,
    pair_persistence_median: 2,
    interpretation: 'AOI-wide offset-anomaly review candidate; not a confirmed displacement or hazard',
    goff_series: status === 'MEASURED' ? [{
      series_key: ['PR', '048', 'D', '074', '2000', 'SH', 'P05023'],
      status: 'MEASURED',
      home_series: true,
      pooled: null,
      pairs: pairs.map((pair, index) => ({
        product_id: `GOFF-00${index + 1}`,
        reference_date: '20260620',
        secondary_date: '20260702',
        span_days: 12,
        status: pair.status,
        ...(pair.rate !== undefined ? { interval_rate_mm_day: pair.rate } : {}),
        ...(pair.se !== undefined ? { interval_rate_standard_error_mm_day: pair.se } : {}),
        ...(pair.rate !== undefined && pair.se !== undefined
          ? { interval_rate_95pct_ci_mm_day: [pair.rate - 1.96 * pair.se, pair.rate + 1.96 * pair.se] as [number, number] }
          : {}),
        reader_detect_floor_mm_day: 20,
        inside_pixels: 10,
      })),
    }] : [],
    gunw_status: ['WITHHELD_NO_COMPATIBLE_REPEATED_NETWORK'],
  };
}

function emptyAggregate(): AreaAggregate {
  return {
    polygonCount: 0,
    measuredPolygonCount: 0,
    invalidPolygonCount: 0,
    pooled: null,
    counts: { measuredPairs: 0, belowFloorPairs: 0, noRatePairs: 0 },
  };
}

describe('Stage 2 pooled estimator (poolIntervalRates)', () => {
  it('reproduces Stage 2 exactly for run #23 polygon C003 home series', () => {
    // Real per-pair values from stage2-result.json for
    // GOFF_PR_P05023_D048_F074_BW2000_SH-C003, home series D048 BW2000:
    // GOFF-007 MEASURED 117.84497244896318 +/- 16.40951915551116,
    // GOFF-013 BELOW_FLOOR 51.45478957109382 +/- 14.15782887942901.
    // Stage 2 pooled: 79.78575827266928 +/- 10.71950262306728,
    // 95% CI [58.775533131457415, 100.79598341388115]. The BELOW_FLOOR pair
    // is pooled with its uncertainty, not treated as zero.
    const pooled = poolIntervalRates([
      { rate_mm_day: 117.84497244896318, standard_error_mm_day: 16.40951915551116 },
      { rate_mm_day: 51.45478957109382, standard_error_mm_day: 14.15782887942901 },
    ]);
    expect(pooled).not.toBeNull();
    expect(pooled?.rate_mm_day).toBeCloseTo(79.78575827266928, 10);
    expect(pooled?.standard_error_mm_day).toBeCloseTo(10.71950262306728, 10);
    expect(pooled?.ci_95pct_mm_day[0]).toBeCloseTo(58.775533131457415, 10);
    expect(pooled?.ci_95pct_mm_day[1]).toBeCloseTo(100.79598341388115, 10);
    expect(pooled?.pair_count).toBe(2);
  });

  it('returns a single pair unchanged', () => {
    const pooled = poolIntervalRates([{ rate_mm_day: 10, standard_error_mm_day: 2 }]);
    expect(pooled?.rate_mm_day).toBe(10);
    expect(pooled?.standard_error_mm_day).toBe(2);
    expect(pooled?.ci_95pct_mm_day).toEqual([10 - 3.92, 10 + 3.92]);
    expect(pooled?.pair_count).toBe(1);
  });

  it('returns null when nothing qualifies, and ignores bad entries instead of treating them as zero', () => {
    expect(poolIntervalRates([])).toBeNull();
    expect(poolIntervalRates([
      { rate_mm_day: 10, standard_error_mm_day: 0 },
      { rate_mm_day: 10, standard_error_mm_day: Number.NaN },
      { rate_mm_day: Number.NaN, standard_error_mm_day: 2 },
    ])).toBeNull();
    const pooled = poolIntervalRates([
      { rate_mm_day: 10, standard_error_mm_day: 2 },
      { rate_mm_day: 999, standard_error_mm_day: 0 },
    ]);
    expect(pooled?.rate_mm_day).toBe(10);
    expect(pooled?.pair_count).toBe(1);
  });

  it('weights by inverse variance, so the tighter pair dominates', () => {
    const pooled = poolIntervalRates([
      { rate_mm_day: 0, standard_error_mm_day: 1 },
      { rate_mm_day: 100, standard_error_mm_day: 100 },
    ]);
    expect(pooled).not.toBeNull();
    expect(pooled?.rate_mm_day ?? 0).toBeLessThan(1);
  });
});

describe('collectMeasuredPairRates', () => {
  it('pools MEASURED and BELOW_FLOOR pairs and counts the rest', () => {
    const polygon = testPolygon('P1', { lon: 85.5, lat: 28.2 }, [
      { status: 'MEASURED', rate: 10, se: 1 },
      { status: 'BELOW_FLOOR', rate: 4, se: 2 },
      { status: 'INSUFFICIENT_INSIDE_SUPPORT' },
      { status: 'MEASURED' },
    ]);
    const collected = collectMeasuredPairRates(polygon);
    expect(collected.rates).toHaveLength(2);
    expect(collected.counts).toEqual({ measuredPairs: 1, belowFloorPairs: 1, noRatePairs: 2 });
  });
});

describe('pointInRing', () => {
  const square: LonLat[] = [[0, 0], [10, 0], [10, 10], [0, 10]];
  it('classifies inside, outside, edge and vertex the way the editors do', () => {
    expect(pointInRing(5, 5, square)).toBe(true);
    expect(pointInRing(15, 5, square)).toBe(false);
    expect(pointInRing(0, 5, square)).toBe(true);
    expect(pointInRing(10, 10, square)).toBe(true);
    expect(pointInRing(-1, -1, square)).toBe(false);
  });
});

describe('drawn-area aggregation', () => {
  const inside = testPolygon('IN', { lon: 85.5, lat: 28.2 }, [
    { status: 'MEASURED', rate: 10, se: 1 },
    { status: 'MEASURED', rate: 12, se: 1 },
  ]);
  const invalidInside = testPolygon('INV', { lon: 85.501, lat: 28.201 }, [], 'INVALID_FLAGGED_POLYGON');
  const outside = testPolygon('OUT', { lon: 86.5, lat: 29.2 }, [
    { status: 'MEASURED', rate: 500, se: 1 },
  ]);
  const ring: LonLat[] = [
    [85.49, 28.19], [85.51, 28.19], [85.51, 28.21], [85.49, 28.21], [85.49, 28.19],
  ];

  it('pools only the polygons whose centroid falls inside the drawn area', () => {
    expect(polygonsInDrawnArea([inside, invalidInside, outside], ring)).toHaveLength(2);
    const aggregate = aggregateDrawnArea([inside, invalidInside, outside], ring);
    expect(aggregate.polygonCount).toBe(2);
    expect(aggregate.measuredPolygonCount).toBe(1);
    expect(aggregate.invalidPolygonCount).toBe(1);
    expect(aggregate.pooled?.rate_mm_day).toBeCloseTo(11, 10);
    expect(aggregate.pooled?.pair_count).toBe(2);
    expect(aggregate.counts.measuredPairs).toBe(2);
  });

  it('returns an empty aggregate for a missing or degenerate ring', () => {
    expect(aggregateDrawnArea([inside], null)).toEqual(emptyAggregate());
    expect(aggregateDrawnArea([inside], [[85.5, 28.2], [85.51, 28.2]])).toEqual(emptyAggregate());
  });

  it('returns no pooled rate when the area holds only invalid polygons', () => {
    const aggregate = aggregateDrawnArea([invalidInside], ring);
    expect(aggregate.polygonCount).toBe(1);
    expect(aggregate.invalidPolygonCount).toBe(1);
    expect(aggregate.pooled).toBeNull();
  });
});

describe('relative movement', () => {
  it('subtracts the reference and propagates the uncertainty', () => {
    const relative = relativeMovement(
      { rate_mm_day: 10, standard_error_mm_day: 1, ci_95pct_mm_day: [8.04, 11.96], pair_count: 2 },
      { rate_mm_day: 4, standard_error_mm_day: 2, ci_95pct_mm_day: [0.08, 7.92], pair_count: 3 },
    );
    expect(relative?.rate_mm_day).toBe(6);
    expect(relative?.standard_error_mm_day).toBeCloseTo(Math.sqrt(5), 10);
    expect(relative?.ci_95pct_mm_day[0]).toBeCloseTo(6 - 1.96 * Math.sqrt(5), 10);
    expect(relative?.target_pair_count).toBe(2);
    expect(relative?.reference_pair_count).toBe(3);
  });

  it('is null when either side was not measured — not measured is not zero', () => {
    expect(relativeMovement(null, {
      rate_mm_day: 4, standard_error_mm_day: 2, ci_95pct_mm_day: [0.08, 7.92], pair_count: 1,
    })).toBeNull();
    expect(relativeMovement({
      rate_mm_day: 10, standard_error_mm_day: 1, ci_95pct_mm_day: [8.04, 11.96], pair_count: 1,
    }, null)).toBeNull();
  });

  it('detects whether an interval excludes zero', () => {
    expect(intervalExcludesZero([1, 5])).toBe(true);
    expect(intervalExcludesZero([-5, -1])).toBe(true);
    expect(intervalExcludesZero([-1, 5])).toBe(false);
    expect(intervalExcludesZero([0, 5])).toBe(false);
  });
});

describe('units and the implausible-rate rule', () => {
  it('converts mm/day to cm/year', () => {
    expect(mmDayToCmYear(10)).toBe(365);
    expect(mmDayToCmYear(158.25)).toBeCloseTo(5776.125, 6);
  });

  it('flags a metre a day and above as not credible, and nothing below', () => {
    expect(isImplausibleRate(999.99)).toBe(false);
    expect(isImplausibleRate(1000)).toBe(true);
    expect(isImplausibleRate(9256.6)).toBe(true);
  });

  it('formats rates en-GB', () => {
    expect(formatRate(9256.6)).toBe('9,256.60');
    expect(formatRate(158.25)).toBe('158.25');
    expect(formatCmYear(10)).toBe('365.0');
  });

  it('formats the run window', () => {
    expect(formatWindow('2026-06-20', '2026-08-23')).toBe('20 Jun → 23 Aug 2026');
    expect(formatWindow('bad', '2026-08-23')).toBe('bad to 2026-08-23');
  });
});

describe('plain-language verdicts', () => {
  it('says nothing was measured when the area holds no measured polygon', () => {
    const verdict = verdictForDrawnArea(emptyAggregate(), null);
    expect(verdict.kind).toBe('no-measurement');
    expect(verdict.headline).toBe('Nothing measured here');
    expect(verdict.explanation).toContain('not the same as zero movement');
  });

  it('flags an artifact-scale rate as not credible even when its interval excludes zero', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 9256.6, standard_error_mm_day: 100, ci_95pct_mm_day: [9060, 9453], pair_count: 2 },
    };
    const verdict = verdictForDrawnArea(aggregate, null);
    expect(verdict.kind).toBe('not-credible');
    expect(verdict.headline).toBe('Not credible as ground movement');
  });

  it('calls it moving when the interval excludes zero, and says so plainly', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 10, standard_error_mm_day: 1, ci_95pct_mm_day: [8.04, 11.96], pair_count: 2 },
    };
    const verdict = verdictForDrawnArea(aggregate, null);
    expect(verdict.kind).toBe('moving');
    expect(verdict.explanation).toContain('10.00 mm/day');
  });

  it('calls it no clear movement when the interval covers zero', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 2, standard_error_mm_day: 2, ci_95pct_mm_day: [-1.92, 5.92], pair_count: 2 },
    };
    const verdict = verdictForDrawnArea(aggregate, null);
    expect(verdict.kind).toBe('no-clear-movement');
    expect(verdict.explanation).toContain('does not prove the ground is still');
  });

  it('judges the relative movement when a reference area exists', () => {
    const target: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 10, standard_error_mm_day: 1, ci_95pct_mm_day: [8.04, 11.96], pair_count: 2 },
    };
    const referenceClear: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 1, standard_error_mm_day: 1, ci_95pct_mm_day: [-0.96, 2.96], pair_count: 2 },
    };
    expect(verdictForDrawnArea(target, referenceClear).kind).toBe('moving');
    const referenceSame: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 9, standard_error_mm_day: 1, ci_95pct_mm_day: [7.04, 10.96], pair_count: 2 },
    };
    expect(verdictForDrawnArea(target, referenceSame).kind).toBe('no-clear-movement');
  });

  it('says when the number rests on a single pair', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 10, standard_error_mm_day: 1, ci_95pct_mm_day: [8.04, 11.96], pair_count: 1 },
    };
    expect(verdictForDrawnArea(aggregate, null).explanation).toContain('single pair');
  });
});

describe('homeSeriesPooled', () => {
  it('returns the home-series pooled rate and null when there is none', () => {
    const polygon = testPolygon('P1', { lon: 85.5, lat: 28.2 }, [{ status: 'MEASURED', rate: 10, se: 1 }]);
    polygon.goff_series[0]!.pooled = {
      estimator: 'inverse-variance-weighted mean of per-pair interval rates',
      window: 'window-average rate over the pairs used; not an instantaneous rate',
      pair_count: 1,
      rate_mm_day: 10,
      standard_error_mm_day: 1,
      ci_95pct_mm_day: [8.04, 11.96],
    };
    expect(homeSeriesPooled(polygon)?.rate_mm_day).toBe(10);
    const invalid = testPolygon('P2', { lon: 85.5, lat: 28.2 }, [], 'INVALID_FLAGGED_POLYGON');
    expect(homeSeriesPooled(invalid)).toBeNull();
  });
});

describe('countsLine', () => {
  it('adds up: the total is the sum of all three categories, and the pooled pairs are named', () => {
    // The live production check showed a target panel reading
    // "8 pairs (3 measured, 5 below the detect floor, 4 without a rate)"
    // — 3 + 5 + 4 is 12, not 8. The total counted only the pooled pairs
    // while the breakdown listed all three categories.
    const target: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 2,
      measuredPolygonCount: 2,
      pooled: { rate_mm_day: 22.73, standard_error_mm_day: 1, ci_95pct_mm_day: [20, 25], pair_count: 8 },
      counts: { measuredPairs: 3, belowFloorPairs: 5, noRatePairs: 4 },
    };
    expect(countsLine(target)).toBe(
      'Based on 2 measured flagged areas; 12 pairs examined (3 measured, 5 below the detect floor, 4 without a rate), of which 8 enter the pooled rate.',
    );
  });

  it('adds up for the live reference panel too', () => {
    const reference: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 4,
      measuredPolygonCount: 4,
      pooled: { rate_mm_day: 8.09, standard_error_mm_day: 1, ci_95pct_mm_day: [6, 10], pair_count: 16 },
      counts: { measuredPairs: 4, belowFloorPairs: 12, noRatePairs: 8 },
    };
    expect(countsLine(reference)).toBe(
      'Based on 4 measured flagged areas; 24 pairs examined (4 measured, 12 below the detect floor, 8 without a rate), of which 16 enter the pooled rate.',
    );
  });

  it('adds up on a real aggregate, and names invalid areas inside the drawing', () => {
    const inside = testPolygon('IN', { lon: 85.5, lat: 28.2 }, [
      { status: 'MEASURED', rate: 10, se: 1 },
      { status: 'BELOW_FLOOR', rate: 4, se: 2 },
      { status: 'INSUFFICIENT_INSIDE_SUPPORT' },
      { status: 'MEASURED' },
    ]);
    const invalidInside = testPolygon('INV', { lon: 85.501, lat: 28.201 }, [], 'INVALID_FLAGGED_POLYGON');
    const ring: LonLat[] = [
      [85.49, 28.19], [85.51, 28.19], [85.51, 28.21], [85.49, 28.21], [85.49, 28.19],
    ];
    const aggregate = aggregateDrawnArea([inside, invalidInside], ring);
    expect(aggregate.counts).toEqual({ measuredPairs: 1, belowFloorPairs: 1, noRatePairs: 2 });
    expect(countsLine(aggregate)).toBe(
      'Based on 1 measured flagged area; 4 pairs examined (1 measured, 1 below the detect floor, 2 without a rate), of which 2 enter the pooled rate; 1 invalid area inside your drawing with no velocity.',
    );
  });

  it('keeps the singulars straight', () => {
    const single: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: { rate_mm_day: 10, standard_error_mm_day: 1, ci_95pct_mm_day: [8, 12], pair_count: 1 },
      counts: { measuredPairs: 1, belowFloorPairs: 0, noRatePairs: 0 },
    };
    expect(countsLine(single)).toBe(
      'Based on 1 measured flagged area; 1 pair examined (1 measured, 0 below the detect floor, 0 without a rate), of which 1 enters the pooled rate.',
    );
  });
});

describe('flagging rule filter', () => {
  it('opens on the 12-pixel rule (uncalibrated — exploratory)', () => {
    expect(DEFAULT_FLAGGING_RULE).toBe('12px');
    expect(FLAGGING_RULES['12px'].minPixels).toBe(12);
    expect(FLAGGING_RULES['10px'].minPixels).toBe(10);
    expect(FLAGGING_RULES['12px'].shortLabel).toBe('12 pixels (uncalibrated)');
    expect(FLAGGING_RULES['12px'].standingNote).toContain('Uncalibrated (exploratory)');
    expect(FLAGGING_RULES['12px'].standingNote).not.toContain('Calibrated rule');
  });

  it('counts 46 flagged / 46 measured under both rules', () => {
    // The counts come from the data file, not from hard-coded strings:
    // run #23 was flagged under policy v2.0 (12 px minimum), so every
    // polygon is at or above 12 pixels and both rules show the same 46.
    expect(ruleCounts(run23.polygons, '12px')).toEqual({ total: 46, measured: 46, invalid: 0 });
    expect(ruleCounts(run23.polygons, '10px')).toEqual({ total: 46, measured: 46, invalid: 0 });
  });

  it('hides nothing under either rule — no polygon is below 12 px', () => {
    const dropped = run23.polygons.filter((polygon) => polygon.pixels_approx < 12);
    expect(dropped).toHaveLength(0);
    expect(run23.polygons.every((polygon) => polygon.status === 'MEASURED')).toBe(true);
  });

  it('has no D149-track candidate under either rule', () => {
    // The D149-track candidate (11 px, 158.25 mm/day in run #16) is not
    // in this run: the v2.0 screen never flagged it.
    const d149 = 'GOFF_PR_P05023_D149_F074_BW2000_SH-C001';
    expect(run23.polygons.some((polygon) => polygon.candidate_id === d149)).toBe(false);
    const under10 = visiblePolygons(run23.polygons, '10px');
    const under12 = visiblePolygons(run23.polygons, '12px');
    expect(under10.some((polygon) => polygon.candidate_id === d149)).toBe(false);
    expect(under12.some((polygon) => polygon.candidate_id === d149)).toBe(false);
  });

  it('has no artifact-scale rate: the fastest home rate is 288.50 mm/day', () => {
    // The artifact-scale D048 C015 (9,256.60 mm/day in run #16) is not
    // in this run: it was below 12 px and the v2.0 screen never flagged
    // it. The fastest home rate now is D048 C011 at 288.50 mm/day.
    const c015 = run23.polygons.find(
      (polygon) => polygon.candidate_id === 'GOFF_PR_P05023_D048_F074_BW2000_SH-C015',
    );
    expect(c015).toBeUndefined();
    const homeRates = run23.polygons.map((polygon) => {
      const home = polygon.goff_series.find((series) => series.home_series);
      return home?.pooled?.rate_mm_day ?? 0;
    });
    expect(Math.max(...homeRates)).toBeCloseTo(288.4991670843136, 6);
    expect(homeRates.every((rate) => rate < 1000)).toBe(true);
  });
});

describe('adopting a flagged area as the target', () => {
  const measured = run23.polygons.find(
    (polygon) => polygon.candidate_id === 'GOFF_PR_P05023_D048_F074_BW2000_SH-C013',
  ) as FlaggedPolygonRecord;
  // Run #23 has no invalid polygons at all, so the invalid fixture is
  // built synthetically instead of being read from the data file.
  const invalid = testPolygon(
    'GOFF_PR_P05023_TEST_INVALID',
    { lon: 85.5, lat: 28.25 },
    [],
    'INVALID_FLAGGED_POLYGON',
  );

  it('adopts a measured polygon: its first ring is the target ring', () => {
    const ring = adoptTargetRing(measured);
    expect(ring).not.toBeNull();
    expect(ring?.length).toBe(measured.geometry.coordinates[0]?.length);
    expect(ring?.[0]).toEqual(measured.geometry.coordinates[0]?.[0]);
  });

  it('does not adopt an invalid polygon: no ring, no velocity', () => {
    expect(adoptTargetRing(invalid)).toBeNull();
  });

  it('decides a click by mode: target adopts measured, selects invalid; reference ignores; idle selects', () => {
    expect(resolveFlaggedClick('target', measured)).toBe('adopt');
    expect(resolveFlaggedClick('target', invalid)).toBe('select');
    expect(resolveFlaggedClick('reference', measured)).toBe('ignore');
    expect(resolveFlaggedClick('reference', invalid)).toBe('ignore');
    expect(resolveFlaggedClick(null, measured)).toBe('select');
    expect(resolveFlaggedClick(null, invalid)).toBe('select');
  });

  it('measures an adopted polygon with the same aggregate as pasting its exact ring', () => {
    // Adopting must behave exactly like pasting the polygon's WKT: the
    // same ring through the same estimator gives the same pooled rate.
    const ring = adoptTargetRing(measured) as LonLat[];
    const pasted = aggregateDrawnArea(run23.polygons, ring);
    const adopted = aggregateDrawnArea(run23.polygons, ring, measured.candidate_id);
    expect(adopted.pooled).toEqual(pasted.pooled);
    expect(adopted.measuredPolygonCount).toBe(1);
    expect(adopted.pooled?.rate_mm_day).toBeCloseTo(7.8, 1);
  });

  it('measures a concave adopted polygon whose centroid falls outside its own ring', () => {
    // Six measured polygons in run #23 (D048 C001/C003/C009, A098
    // C012/C014/C022) have centroids outside their own outer ring.
    // Centroid containment alone would measure an adopted C003 as
    // nothing; the adopted polygon is the target itself, so its pairs
    // must enter the pool.
    const c003 = run23.polygons.find(
      (polygon) => polygon.candidate_id === 'GOFF_PR_P05023_D048_F074_BW2000_SH-C003',
    ) as FlaggedPolygonRecord;
    const exteriorRing =
      c003.geometry.type === 'Polygon' ? c003.geometry.coordinates[0] ?? [] : [];
    expect(pointInRing(c003.centroid.lon, c003.centroid.lat, exteriorRing)).toBe(false);
    const ring = adoptTargetRing(c003) as LonLat[];
    expect(aggregateDrawnArea(run23.polygons, ring).pooled).toBeNull();
    const adopted = aggregateDrawnArea(run23.polygons, ring, c003.candidate_id);
    expect(adopted.measuredPolygonCount).toBe(1);
    expect(adopted.pooled).not.toBeNull();
  });

  it('measures every adoptable measured polygon, under both rules', () => {
    for (const rule of ['12px', '10px'] as const) {
      const shown = visiblePolygons(run23.polygons, rule);
      for (const polygon of shown.filter((item) => item.status === 'MEASURED')) {
        if (!canAdoptAsTarget(polygon)) {
          // A measured multi-ring polygon cannot be adopted: its rate
          // is shown, but adopting its first ring alone would measure
          // a different area than the flagged one.
          expect(adoptTargetRing(polygon)).toBeNull();
          expect(adoptionBlockedReason(polygon)).toContain('more than one ring');
          continue;
        }
        const ring = adoptTargetRing(polygon) as LonLat[];
        const adopted = aggregateDrawnArea(shown, ring, polygon.candidate_id);
        expect(adopted.measuredPolygonCount).toBeGreaterThanOrEqual(1);
        expect(adopted.pooled).not.toBeNull();
      }
    }
  });

  it('counts 31 adoptable and 15 adoption-blocked measured polygons', () => {
    const adoptable = run23.polygons.filter((polygon) => canAdoptAsTarget(polygon));
    const blocked = run23.polygons.filter(
      (polygon) => polygon.status === 'MEASURED' && !canAdoptAsTarget(polygon),
    );
    expect(adoptable).toHaveLength(31);
    expect(blocked).toHaveLength(15);
  });

  it('does not double-count an adopted polygon whose centroid is inside its ring', () => {
    const ring = adoptTargetRing(measured) as LonLat[];
    const plain = aggregateDrawnArea(run23.polygons, ring);
    const adopted = aggregateDrawnArea(run23.polygons, ring, measured.candidate_id);
    expect(adopted.polygonCount).toBe(plain.polygonCount);
    expect(adopted.counts).toEqual(plain.counts);
  });

  it('keeps an adopted target after a rule switch only while its polygon is shown', () => {
    // Both rules show the same 46 areas in run #23, so a shown target
    // survives a switch either way; a target whose polygon is not in
    // the new list — the D149-track candidate is not in this run at all —
    // is cleared.
    const d149 = 'GOFF_PR_P05023_D149_F074_BW2000_SH-C001';
    const c023 = 'GOFF_PR_P05023_A098_F016_BW4000_SH-C023';
    expect(
      adoptedTargetAfterRuleChange(c023, visiblePolygons(run23.polygons, '10px')),
    ).toBe(c023);
    expect(
      adoptedTargetAfterRuleChange(c023, visiblePolygons(run23.polygons, '12px')),
    ).toBe(c023);
    expect(
      adoptedTargetAfterRuleChange(d149, visiblePolygons(run23.polygons, '10px')),
    ).toBeNull();
    expect(
      adoptedTargetAfterRuleChange(d149, visiblePolygons(run23.polygons, '12px')),
    ).toBeNull();
    expect(adoptedTargetAfterRuleChange(null, visiblePolygons(run23.polygons, '12px'))).toBeNull();
  });
});

describe('multi-ring flagged geometry (Stage 2 contract 1.1)', () => {
  const outer: LonLat[] = [
    [85.499, 28.199], [85.501, 28.199], [85.501, 28.201], [85.499, 28.201], [85.499, 28.199],
  ];
  const hole: LonLat[] = [
    [85.4998, 28.1998], [85.5002, 28.1998], [85.5002, 28.2002], [85.4998, 28.2002], [85.4998, 28.1998],
  ];
  const secondPart: LonLat[] = [
    [85.502, 28.202], [85.503, 28.202], [85.503, 28.203], [85.502, 28.203], [85.502, 28.202],
  ];
  const holed = testPolygon(
    'HOLED', { lon: 85.5, lat: 28.2 },
    [{ status: 'MEASURED', rate: 10, se: 1 }],
    'MEASURED',
    { type: 'Polygon', coordinates: [outer, hole] },
  );
  const multi = testPolygon(
    'MULTI', { lon: 85.5, lat: 28.2 },
    [{ status: 'MEASURED', rate: 10, se: 1 }],
    'MEASURED',
    { type: 'MultiPolygon', coordinates: [[outer], [secondPart]] },
  );
  const single = testPolygon(
    'SINGLE', { lon: 85.5, lat: 28.2 },
    [{ status: 'MEASURED', rate: 10, se: 1 }],
  );

  it('recognises a single-ring polygon and nothing else as single-ring', () => {
    expect(isSingleRingGeometry(single)).toBe(true);
    expect(isSingleRingGeometry(holed)).toBe(false);
    expect(isSingleRingGeometry(multi)).toBe(false);
  });

  it('adopts a measured single-ring polygon but not a holed or multipolygon one', () => {
    const ring = adoptTargetRing(single);
    expect(ring).not.toBeNull();
    expect(ring?.length).toBe(5);
    expect(ring?.[0]?.[0]).toBeCloseTo(85.499, 10);
    expect(ring?.[0]?.[1]).toBeCloseTo(28.199, 10);
    // Adopting the first ring alone would measure a subset of the
    // flagged area, so a holed or multipolygon measured polygon is
    // not adoptable — its velocity is unaffected.
    expect(adoptTargetRing(holed)).toBeNull();
    expect(adoptTargetRing(multi)).toBeNull();
    expect(canAdoptAsTarget(single)).toBe(true);
    expect(canAdoptAsTarget(holed)).toBe(false);
    expect(canAdoptAsTarget(multi)).toBe(false);
  });

  it('routes a target-draw click on a holed measured polygon to select, not adopt', () => {
    expect(resolveFlaggedClick('target', single)).toBe('adopt');
    expect(resolveFlaggedClick('target', holed)).toBe('select');
    expect(resolveFlaggedClick('target', multi)).toBe('select');
    expect(resolveFlaggedClick(null, holed)).toBe('select');
    expect(resolveFlaggedClick('reference', holed)).toBe('ignore');
  });

  it('names why adoption is blocked, and says nothing when it is not', () => {
    expect(adoptionBlockedReason(single)).toBeNull();
    expect(adoptionBlockedReason(holed)).toContain('more than one ring');
    expect(adoptionBlockedReason(multi)).toContain('more than one ring');
    expect(adoptionBlockedReason(holed)).toContain('It is measured');
  });

  it('flattens every ring for drawing, holes and extra parts included', () => {
    expect(geometryRings(single)).toHaveLength(1);
    expect(geometryRings(holed)).toHaveLength(2);
    expect(geometryRings(holed)[1]).toEqual(hole);
    expect(geometryRings(multi)).toHaveLength(2);
    expect(geometryRings(multi)[1]).toEqual(secondPart);
  });

  it('counts a measured holed polygon as measured in a drawn-area aggregate', () => {
    const ring: LonLat[] = [
      [85.49, 28.19], [85.51, 28.19], [85.51, 28.21], [85.49, 28.21], [85.49, 28.19],
    ];
    const aggregate = aggregateDrawnArea([holed, multi], ring);
    expect(aggregate.measuredPolygonCount).toBe(2);
    expect(aggregate.invalidPolygonCount).toBe(0);
    expect(aggregate.pooled?.rate_mm_day).toBeCloseTo(10, 10);
  });
});

describe('FD-23 outcome shape (Stage 2 contract 1.1)', () => {
  // The FD-23 acceptance re-run measured all 46 candidates: the 31
  // single-ring polygons plus the 15 previously invalid multi-ring
  // ones (2–6 rings each), with zero INVALID_FLAGGED_POLYGON. The
  // page must therefore count all 46 as measured and none as invalid.
  // The live data file is now run #23 (46 measured, 0 invalid); this
  // test guards the rendering logic against the fixed outcome using
  // synthetic polygons, not the live file.
  it('counts 46 measured and 0 invalid when the 15 multi-ring flags are measured', () => {
    const polygons: FlaggedPolygonRecord[] = [];
    for (let index = 0; index < 46; index += 1) {
      const holed = index >= 31;
      const lon = 85.5 + (index % 8) * 0.002;
      const lat = 28.2 + Math.floor(index / 8) * 0.002;
      polygons.push(testPolygon(
        `FD23-C${String(index + 1).padStart(3, '0')}`,
        { lon, lat },
        [{ status: 'MEASURED', rate: 10 + index, se: 1 }],
        'MEASURED',
        holed
          ? {
              type: 'Polygon',
              coordinates: [
                [
                  [lon - 0.001, lat - 0.001], [lon + 0.001, lat - 0.001],
                  [lon + 0.001, lat + 0.001], [lon - 0.001, lat + 0.001],
                  [lon - 0.001, lat - 0.001],
                ],
                [
                  [lon - 0.0002, lat - 0.0002], [lon + 0.0002, lat - 0.0002],
                  [lon + 0.0002, lat + 0.0002], [lon - 0.0002, lat + 0.0002],
                  [lon - 0.0002, lat - 0.0002],
                ],
              ],
            }
          : undefined,
        // FD-23 ran under policy v2.0 (12 px minimum): every flag has
        // at least 12 pixels, so all 46 are visible under the 12px rule.
        12,
      ));
    }
    expect(ruleCounts(polygons, '12px')).toEqual({ total: 46, measured: 46, invalid: 0 });
    expect(visiblePolygons(polygons, '12px')).toHaveLength(46);
    const ring: LonLat[] = [
      [85.49, 28.19], [85.52, 28.19], [85.52, 28.22], [85.49, 28.22], [85.49, 28.19],
    ];
    const aggregate = aggregateDrawnArea(polygons, ring);
    expect(aggregate.measuredPolygonCount).toBe(46);
    expect(aggregate.invalidPolygonCount).toBe(0);
    expect(aggregate.pooled).not.toBeNull();
  });
});
