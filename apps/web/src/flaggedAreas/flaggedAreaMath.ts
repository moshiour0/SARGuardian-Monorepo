/**
 * Flagged-area measurement math for the interactive Langtang map.
 *
 * Everything here is pure: no map, no network, no React. The estimator is
 * the Stage 2 estimator, not a new one — see
 * engines/find-displacements/stage2/stage2_flagged_velocity.py
 * (_measure_goff_series, lines ~396-415):
 *
 *   - only pairs with status MEASURED or BELOW_FLOOR and a finite standard
 *     error above zero enter the pool (a BELOW_FLOOR pair is reported with
 *     its uncertainty, not as zero and not hidden);
 *   - weights are w = 1 / se^2, pooled rate = sum(w * rate) / sum(w);
 *   - pooled standard error = sqrt(1 / sum(w));
 *   - 95% interval = rate +/- 1.96 * se.
 *
 * A drawn area aggregates the same way: every measured pair of every flagged
 * polygon whose centroid falls inside the drawn area enters one pool. Each
 * pair is a distinct product (a product belongs to exactly one series), so
 * nothing is double-counted. GOFF and GUNW are never combined — GUNW has no
 * velocity anywhere in run #16, so there is nothing to combine.
 *
 * A drawn area counts a flagged polygon by its centroid. That is a stated
 * simplification: the per-pair rates were measured over the whole polygon,
 * so a polygon that only partly overlaps the drawn area still contributes
 * its whole-polygon rate. The panel always says how many polygons and pairs
 * the number rests on.
 */

export type LonLat = [number, number];

/**
 * The flagging rule the page shows. Both rules read the same run data
 * file; the rule only decides which polygons are shown and measured,
 * by their pixel count, the screen's minimum_component_pixels. The
 * 12 px rule is the screening rule (policy v2.0) and is not calibrated:
 * the calibration re-runs flagged nothing on stable ground. The 10 px
 * rule is exploratory (policy v1.0: one 11 px false positive on stable
 * ground, measured false-positive rate 0.18/km²).
 */
export type FlaggingRule = '12px' | '10px';

/** The rule the page opens on. One line: flip this to '10px' and the
 *  page opens on the exploratory rule instead. */
export const DEFAULT_FLAGGING_RULE: FlaggingRule = '12px';

export type FlaggingRuleDetail = {
  minPixels: number;
  shortLabel: string;
  longLabel: string;
  /** What the visitor is told about this rule's standing. */
  standingNote: string;
};

export const FLAGGING_RULES: Record<FlaggingRule, FlaggingRuleDetail> = {
  '12px': {
    minPixels: 12,
    shortLabel: '12 pixels (screening rule, not calibrated)',
    longLabel: '12-pixel minimum, not calibrated',
    standingNote:
      'Screening rule (policy v2.0), not calibrated: the calibration re-runs flagged nothing on 5.576 km² of stable ground, a false-positive rate of 0/km² in those re-runs. No areas from this run are hidden: all 46 flagged areas are at or above 12 pixels.',
  },
  '10px': {
    minPixels: 10,
    shortLabel: '10 pixels (exploratory)',
    longLabel: '10-pixel minimum: exploratory',
    standingNote:
      'Exploratory rule (policy v1.0): the calibration flagged one 11-pixel patch on stable ground, measured false-positive rate 0.18/km². On this run it shows the same 46 areas as the 12-pixel rule; all are review candidates, not confirmed movement.',
  },
};

export type RuleCounts = { total: number; measured: number; invalid: number };

/** The polygons this rule shows: those at or above its minimum size. */
export function visiblePolygons(
  polygons: FlaggedPolygonRecord[],
  rule: FlaggingRule,
): FlaggedPolygonRecord[] {
  const minPixels = FLAGGING_RULES[rule].minPixels;
  return polygons.filter((polygon) => polygon.pixels_approx >= minPixels);
}

/** Header counts for one rule, computed from the data — not hard-coded. */
export function ruleCounts(polygons: FlaggedPolygonRecord[], rule: FlaggingRule): RuleCounts {
  const visible = visiblePolygons(polygons, rule);
  return {
    total: visible.length,
    measured: visible.filter((polygon) => polygon.status === 'MEASURED').length,
    invalid: visible.filter((polygon) => polygon.status === 'INVALID_FLAGGED_POLYGON').length,
  };
}

export type PairRateInput = {
  rate_mm_day: number;
  standard_error_mm_day: number;
};

export type PooledRate = {
  rate_mm_day: number;
  standard_error_mm_day: number;
  ci_95pct_mm_day: [number, number];
  pair_count: number;
};

export type PairRecord = {
  product_id: string;
  reference_date: string;
  secondary_date: string;
  span_days: number;
  status: string;
  interval_rate_mm_day?: number;
  interval_rate_standard_error_mm_day?: number;
  interval_rate_95pct_ci_mm_day?: [number, number];
  reader_detect_floor_mm_day?: number;
  inside_pixels?: number;
};

export type SeriesPooledRecord = {
  estimator: string;
  window: string;
  pair_count: number;
  rate_mm_day: number;
  standard_error_mm_day: number;
  ci_95pct_mm_day: [number, number];
};

export type GoffSeriesRecord = {
  series_key: string[];
  status: string;
  home_series: boolean;
  pooled: SeriesPooledRecord | null;
  pairs: PairRecord[];
};

export type FlaggedPolygonGeometry =
  | { type: 'Polygon'; coordinates: LonLat[][] }
  | { type: 'MultiPolygon'; coordinates: LonLat[][][] };

export type FlaggedPolygonRecord = {
  candidate_id: string;
  series_id: string | null;
  status: 'MEASURED' | 'INVALID_FLAGGED_POLYGON';
  error: string | null;
  geometry: FlaggedPolygonGeometry;
  centroid: { lon: number; lat: number };
  area_km2: number;
  pixels_approx: number;
  pairs_with_candidate: number;
  pair_persistence_median: number;
  interpretation: string;
  goff_series: GoffSeriesRecord[];
  gunw_status: string[];
};

export type FlaggedAreasFile = {
  schema_version: string;
  provenance: {
    run_id: number;
    job_id: string;
    science_revision: string;
    science_revision_short: string;
    flagging_policy_version: string;
    flagging_policy_status: string;
    previous_filename?: string;
    provenance_correction?: string;
    stage2_status: string;
    screen_status: string;
    window: { start_date: string; end_date: string };
    place_name: string;
    artifact: string;
    artifact_bytes: number;
    artifact_sha256: string;
    derived_from: string[];
    derived_on: string;
    coordinate_rounding: string;
    dropped_fields: string;
    counts: { polygons: number; measured: number; invalid: number };
    honesty: {
      movement_confirmed: boolean;
      hazard_detected: boolean;
      gunw: string;
      detachment_coverage: string;
      validation: string;
    };
  };
  /**
   * How the candidate list in this file is ordered. The list is Stage 1
   * component-size order within each series block (largest first) — it is
   * NOT a priority order, and the velocities shown per candidate play no
   * part in the order. There is no ranking in this file: no rank, score,
   * priority, or "Top N" field exists on any polygon.
   */
  candidate_list_order: {
    rule: string;
    series_blocks: string[];
    is_priority_order: boolean;
    velocities_play_no_part_in_order: boolean;
    note: string;
  };
  aoi_wkt: string;
  polygons: FlaggedPolygonRecord[];
};

/** Display rule, not a science threshold: a rate above 1,000 mm/day is more
 *  than a metre a day, sustained over days. No slope moves like that without
 *  it being visible in the field; the offset tracker is picking up something
 *  else (decorrelation, snow or ice, a bad granule). Such a rate is shown
 *  with its interval but flagged as not credible ground motion. */
export const IMPLAUSIBLE_RATE_MM_DAY = 1000;

export function isImplausibleRate(rateMmDay: number): boolean {
  return Number.isFinite(rateMmDay) && rateMmDay >= IMPLAUSIBLE_RATE_MM_DAY;
}

/** 1 mm/day sustained for a year is 365 mm/year = 36.5 cm/year. */
export function mmDayToCmYear(rateMmDay: number): number {
  return rateMmDay * 36.5;
}

/**
 * The Stage 2 pooled estimator. Only entries with a finite rate and a finite
 * standard error above zero enter the pool; anything else is ignored, never
 * treated as zero. Returns null when nothing qualifies.
 */
export function poolIntervalRates(inputs: PairRateInput[]): PooledRate | null {
  const usable = inputs.filter(
    (input) =>
      Number.isFinite(input.rate_mm_day)
      && Number.isFinite(input.standard_error_mm_day)
      && input.standard_error_mm_day > 0,
  );
  if (usable.length === 0) return null;
  const weights = usable.map((input) => 1 / (input.standard_error_mm_day ** 2));
  const totalWeight = weights.reduce((sum, weight) => sum + weight, 0);
  const rate = usable.reduce(
    (sum, input, index) => sum + (weights[index] ?? 0) * input.rate_mm_day,
    0,
  ) / totalWeight;
  const standardError = Math.sqrt(1 / totalWeight);
  return {
    rate_mm_day: rate,
    standard_error_mm_day: standardError,
    ci_95pct_mm_day: [rate - 1.96 * standardError, rate + 1.96 * standardError],
    pair_count: usable.length,
  };
}

export type AreaPairCounts = {
  measuredPairs: number;
  belowFloorPairs: number;
  noRatePairs: number;
};

/**
 * The per-pair interval rates of one flagged polygon that enter a pool:
 * pairs with status MEASURED or BELOW_FLOOR and a finite rate and standard
 * error above zero — exactly the pairs Stage 2 pools per series. Pairs with
 * any other status (for example INSUFFICIENT_INSIDE_SUPPORT) carry no rate
 * and are counted, not pooled.
 */
export function collectMeasuredPairRates(polygon: FlaggedPolygonRecord): {
  rates: PairRateInput[];
  counts: AreaPairCounts;
} {
  const rates: PairRateInput[] = [];
  const counts: AreaPairCounts = { measuredPairs: 0, belowFloorPairs: 0, noRatePairs: 0 };
  for (const series of polygon.goff_series) {
    for (const pair of series.pairs) {
      if (pair.status === 'MEASURED' || pair.status === 'BELOW_FLOOR') {
        if (
          typeof pair.interval_rate_mm_day === 'number'
          && Number.isFinite(pair.interval_rate_mm_day)
          && typeof pair.interval_rate_standard_error_mm_day === 'number'
          && Number.isFinite(pair.interval_rate_standard_error_mm_day)
          && pair.interval_rate_standard_error_mm_day > 0
        ) {
          rates.push({
            rate_mm_day: pair.interval_rate_mm_day,
            standard_error_mm_day: pair.interval_rate_standard_error_mm_day,
          });
          if (pair.status === 'MEASURED') counts.measuredPairs += 1;
          else counts.belowFloorPairs += 1;
        } else {
          counts.noRatePairs += 1;
        }
      } else {
        counts.noRatePairs += 1;
      }
    }
  }
  return { rates, counts };
}

/**
 * Ray-casting point-in-ring, with a point on an edge treated as inside —
 * the same rule as landslide/engine/investigation.ts isPointInsidePolygon
 * and engines/find-displacements/tools/measure_target_from_raster.py
 * point_in_ring. The ring is [lon, lat] pairs; it need not be closed.
 */
export function pointInRing(longitude: number, latitude: number, ring: LonLat[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i, i += 1) {
    const [xi, yi] = ring[i] ?? [0, 0];
    const [xj, yj] = ring[j] ?? [0, 0];
    const cross = (longitude - xi) * (yj - yi) - (latitude - yi) * (xj - xi);
    const onSegment = Math.abs(cross) < 1e-10
      && longitude >= Math.min(xi, xj) - 1e-10
      && longitude <= Math.max(xi, xj) + 1e-10
      && latitude >= Math.min(yi, yj) - 1e-10
      && latitude <= Math.max(yi, yj) + 1e-10;
    if (onSegment) return true;
    const crosses = yi > latitude !== yj > latitude
      && longitude < ((xj - xi) * (latitude - yi)) / (yj - yi || Number.EPSILON) + xi;
    if (crosses) inside = !inside;
  }
  return inside;
}

/**
 * Flagged polygons whose centroid falls inside the drawn ring. Invalid
 * polygons are included in the count but never contribute a rate.
 */
export function polygonsInDrawnArea(
  polygons: FlaggedPolygonRecord[],
  ring: LonLat[],
): FlaggedPolygonRecord[] {
  if (ring.length < 3) return [];
  return polygons.filter((polygon) => pointInRing(polygon.centroid.lon, polygon.centroid.lat, ring));
}

export type AreaAggregate = {
  /** Flagged polygons whose centroid falls inside the drawn area. */
  polygonCount: number;
  measuredPolygonCount: number;
  invalidPolygonCount: number;
  pooled: PooledRate | null;
  counts: AreaPairCounts;
};

/**
 * Every ring of a flagged polygon's geometry, flattened: all rings of
 * a Polygon (exterior first, then holes) and all rings of every part
 * of a MultiPolygon. Stage 2 measures the whole geometry — holes
 * excluded, all parts included — so the map draws every ring, not
 * just the first.
 */
export function geometryRings(polygon: FlaggedPolygonRecord): LonLat[][] {
  if (polygon.geometry.type === 'MultiPolygon') {
    return polygon.geometry.coordinates.flat();
  }
  return polygon.geometry.coordinates;
}

/** True when the geometry is one exterior ring and nothing else. */
export function isSingleRingGeometry(polygon: FlaggedPolygonRecord): boolean {
  return polygon.geometry.type === 'Polygon' && polygon.geometry.coordinates.length === 1;
}

/**
 * Whether the polygon can be adopted as the target. Adoption turns the
 * polygon into a single-ring WKT target for Known Place analysis, which
 * requires one ring; a measured polygon with holes or several parts
 * cannot be adopted without silently measuring a different area than
 * the flagged one, so it is selected for viewing instead. Its Stage 2
 * velocity is unaffected — adoption and measurement are separate.
 */
export function canAdoptAsTarget(polygon: FlaggedPolygonRecord): boolean {
  return polygon.status === 'MEASURED' && isSingleRingGeometry(polygon);
}

/** Why a measured polygon cannot be adopted, or null when it can. */
export function adoptionBlockedReason(polygon: FlaggedPolygonRecord): string | null {
  if (polygon.status !== 'MEASURED') return null;
  if (isSingleRingGeometry(polygon)) return null;
  return 'This flagged area has more than one ring, so it cannot be adopted as a single-ring target. '
    + 'It is measured, its rate is shown in the panel below, but adopting it would measure a different area than the flagged one.';
}

/**
 * The ring an adopted target measures: the flagged polygon's own ring.
 * Only a MEASURED single-ring polygon can be adopted — a measured
 * polygon has exactly one ring, so its first ring is the whole
 * outline. A measured polygon with holes or several parts returns
 * null: adopting its first ring alone would measure a subset of the
 * flagged area. An invalid polygon has no velocity, so there is
 * nothing to adopt: null.
 */
export function adoptTargetRing(polygon: FlaggedPolygonRecord): LonLat[] | null {
  if (!canAdoptAsTarget(polygon)) return null;
  const first = (polygon.geometry as { type: 'Polygon'; coordinates: LonLat[][] }).coordinates[0];
  if (!first || first.length < 3) return null;
  return first.map(([lon, lat]) => [lon, lat] as LonLat);
}

export type FlaggedClickDecision = 'adopt' | 'select' | 'ignore';

/**
 * What a click on a flagged polygon does, by mode. This is the whole
 * adoption rule in one place, so the page and the tests agree:
 *
 * - target-draw mode + measured polygon → adopt it as the target;
 * - target-draw mode + measured polygon with holes or several parts →
 *   do not adopt (it would measure a different area); select it for
 *   viewing instead, so its rate is shown;
 * - target-draw mode + invalid polygon → do not adopt; select it for
 *   viewing instead, so its no-velocity message is shown;
 * - reference-draw mode → ignore the click: a reference is drawn, never
 *   picked from a flagged area, and the tap must fall through to the
 *   map so it adds a draw corner;
 * - no draw mode (idle) → select it for viewing, as before.
 */
export function resolveFlaggedClick(
  drawingRole: 'target' | 'reference' | null,
  polygon: FlaggedPolygonRecord,
): FlaggedClickDecision {
  if (drawingRole === 'reference') return 'ignore';
  if (drawingRole === 'target') return canAdoptAsTarget(polygon) ? 'adopt' : 'select';
  return 'select';
}

/**
 * An adopted target after a rule switch: it survives only if its polygon
 * is still shown under the new rule. Otherwise the page clears it (with
 * a plain message) instead of keeping a target whose outline is gone.
 */
export function adoptedTargetAfterRuleChange(
  adoptedId: string | null,
  visible: FlaggedPolygonRecord[],
): string | null {
  if (!adoptedId) return null;
  return visible.some((polygon) => polygon.candidate_id === adoptedId) ? adoptedId : null;
}

/**
 * Pool the flagged polygons inside a drawn area with the Stage 2 estimator.
 *
 * `adoptedId` names a polygon adopted as the target: that polygon is the
 * target itself, so its pairs always enter the pool, even when its
 * centroid falls outside its own ring. Five measured polygons in run #16
 * (C003, C009, C012, C014, C022) have centroids outside their own ring —
 * concave outlines — so centroid containment alone would measure an
 * adopted C003 as nothing. The adopted polygon is counted once, never
 * twice: when its centroid is inside the ring it is already in the set.
 * Every other polygon is included by centroid, exactly as for a drawn
 * or pasted area, so the estimator itself does not change.
 */
export function aggregateDrawnArea(
  polygons: FlaggedPolygonRecord[],
  ring: LonLat[] | null,
  adoptedId: string | null = null,
): AreaAggregate {
  const empty: AreaAggregate = {
    polygonCount: 0,
    measuredPolygonCount: 0,
    invalidPolygonCount: 0,
    pooled: null,
    counts: { measuredPairs: 0, belowFloorPairs: 0, noRatePairs: 0 },
  };
  if (!ring || ring.length < 3) return empty;
  const inside = polygonsInDrawnArea(polygons, ring);
  if (adoptedId) {
    const adopted = polygons.find((polygon) => polygon.candidate_id === adoptedId);
    if (adopted && !inside.some((polygon) => polygon.candidate_id === adoptedId)) {
      inside.push(adopted);
    }
  }
  const rates: PairRateInput[] = [];
  const counts: AreaPairCounts = { measuredPairs: 0, belowFloorPairs: 0, noRatePairs: 0 };
  let measuredPolygonCount = 0;
  let invalidPolygonCount = 0;
  for (const polygon of inside) {
    if (polygon.status === 'INVALID_FLAGGED_POLYGON') {
      invalidPolygonCount += 1;
      continue;
    }
    measuredPolygonCount += 1;
    const collected = collectMeasuredPairRates(polygon);
    rates.push(...collected.rates);
    counts.measuredPairs += collected.counts.measuredPairs;
    counts.belowFloorPairs += collected.counts.belowFloorPairs;
    counts.noRatePairs += collected.counts.noRatePairs;
  }
  return {
    polygonCount: inside.length,
    measuredPolygonCount,
    invalidPolygonCount,
    pooled: poolIntervalRates(rates),
    counts,
  };
}

export type RelativeMovement = {
  rate_mm_day: number;
  standard_error_mm_day: number;
  ci_95pct_mm_day: [number, number];
  target_pair_count: number;
  reference_pair_count: number;
};

/**
 * The one-line basis for a drawn area's pooled rate. The total is the sum
 * of the three categories — measured, below the detect floor, without a
 * rate — so the numbers always add up; the rate itself pools only the
 * pairs with a rate (measured + below the detect floor). The earlier
 * version totalled only the pooled pairs while the breakdown listed all
 * three, so it read "8 pairs (3 measured, 5 below the detect floor,
 * 4 without a rate)" — 3 + 5 + 4 is 12, not 8.
 */
export function countsLine(aggregate: AreaAggregate): string {
  const parts = [
    `${aggregate.measuredPolygonCount} measured flagged area${aggregate.measuredPolygonCount === 1 ? '' : 's'}`,
  ];
  const { measuredPairs, belowFloorPairs, noRatePairs } = aggregate.counts;
  const pooledPairs = measuredPairs + belowFloorPairs;
  const totalPairs = pooledPairs + noRatePairs;
  parts.push(
    `${totalPairs} pair${totalPairs === 1 ? '' : 's'} examined (${measuredPairs} measured, ${belowFloorPairs} below the detect floor, ${noRatePairs} without a rate), of which ${pooledPairs} enter${pooledPairs === 1 ? 's' : ''} the pooled rate`,
  );
  if (aggregate.invalidPolygonCount > 0) {
    parts.push(
      `${aggregate.invalidPolygonCount} invalid area${aggregate.invalidPolygonCount === 1 ? '' : 's'} inside your drawing with no velocity`,
    );
  }
  return `Based on ${parts.join('; ')}.`;
}

/**
 * Target minus reference, with uncertainty propagated as the square root of
 * the sum of the two variances (the two pools rest on different polygons
 * and pairs). Null when either side has no pooled rate — not measured is
 * not zero, so a missing reference is never treated as a zero reference.
 */
export function relativeMovement(
  target: PooledRate | null,
  reference: PooledRate | null,
): RelativeMovement | null {
  if (!target || !reference) return null;
  const rate = target.rate_mm_day - reference.rate_mm_day;
  const standardError = Math.sqrt(
    target.standard_error_mm_day ** 2 + reference.standard_error_mm_day ** 2,
  );
  return {
    rate_mm_day: rate,
    standard_error_mm_day: standardError,
    ci_95pct_mm_day: [rate - 1.96 * standardError, rate + 1.96 * standardError],
    target_pair_count: target.pair_count,
    reference_pair_count: reference.pair_count,
  };
}

/** True when a 95% interval lies entirely on one side of zero. */
export function intervalExcludesZero(ci: [number, number]): boolean {
  return ci[0] > 0 || ci[1] < 0;
}

export type AreaVerdict =
  | { kind: 'no-measurement'; headline: string; explanation: string }
  | { kind: 'moving'; headline: string; explanation: string }
  | { kind: 'no-clear-movement'; headline: string; explanation: string }
  | { kind: 'not-credible'; headline: string; explanation: string };

/**
 * The plain-language verdict for a drawn area. The verdict is about the
 * measurement, not about the ground: "no clear movement" means the interval
 * covers zero, not that the ground is still. A single pair behind the
 * number is weak evidence and the explanation says so.
 */
export function verdictForDrawnArea(
  aggregate: AreaAggregate,
  referenceAggregate: AreaAggregate | null,
): AreaVerdict {
  const pooled = aggregate.pooled;
  if (!pooled) {
    return {
      kind: 'no-measurement',
      headline: 'Nothing measured here',
      explanation: 'No measured flagged area falls inside the area you drew, so there is no velocity to show. That is not the same as zero movement, it means nothing was measured here.',
    };
  }
  if (isImplausibleRate(pooled.rate_mm_day)) {
    return {
      kind: 'not-credible',
      headline: 'Not credible as ground movement',
      explanation: 'This rate is more than a metre a day, sustained over days. No slope moves like that without it being visible in the field. The satellite offset tracker is picking up something else here, decorrelation, snow or ice, or a bad granule, not a slope moving a metre a day. The number is shown with its interval, but do not quote it as ground movement.',
    };
  }
  const singlePair = pooled.pair_count === 1;
  const weakNote = singlePair
    ? ' This rests on a single pair, so treat it as weak evidence.'
    : '';
  const relative = referenceAggregate ? relativeMovement(pooled, referenceAggregate.pooled) : null;
  if (relative) {
    if (intervalExcludesZero(relative.ci_95pct_mm_day)) {
      return {
        kind: 'moving',
        headline: 'Moving faster than your reference area',
        explanation: `The target area moves faster than the stable area you drew, by ${formatRate(relative.rate_mm_day)} mm/day (95% interval ${formatRate(relative.ci_95pct_mm_day[0])} to ${formatRate(relative.ci_95pct_mm_day[1])} mm/day).${weakNote}`,
      };
    }
    return {
      kind: 'no-clear-movement',
      headline: 'No clear difference from your reference area',
      explanation: `The difference between the two areas is ${formatRate(relative.rate_mm_day)} mm/day, but the 95% interval (${formatRate(relative.ci_95pct_mm_day[0])} to ${formatRate(relative.ci_95pct_mm_day[1])} mm/day) covers zero, so no difference is established. That does not prove the ground is still, only that this measurement cannot tell them apart.${weakNote}`,
    };
  }
  if (intervalExcludesZero(pooled.ci_95pct_mm_day)) {
    return {
      kind: 'moving',
      headline: 'Moving',
      explanation: `This area moves at ${formatRate(pooled.rate_mm_day)} mm/day relative to the rest of the area (95% interval ${formatRate(pooled.ci_95pct_mm_day[0])} to ${formatRate(pooled.ci_95pct_mm_day[1])} mm/day). Draw a stable area to compare it with for a cleaner reading.${weakNote}`,
    };
  }
  return {
    kind: 'no-clear-movement',
    headline: 'No clear movement',
    explanation: `The measured rate is ${formatRate(pooled.rate_mm_day)} mm/day, but the 95% interval (${formatRate(pooled.ci_95pct_mm_day[0])} to ${formatRate(pooled.ci_95pct_mm_day[1])} mm/day) covers zero, so no movement is established. That does not prove the ground is still, only that this measurement cannot tell.${weakNote}`,
  };
}

/** Two decimals, thousands separated, en-GB: 9256.6 -> "9,256.60". */
export function formatRate(value: number): string {
  return value.toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/** One decimal: 158.25 mm/day -> "577.7 cm/year". */
export function formatCmYear(value: number): string {
  return mmDayToCmYear(value).toLocaleString('en-GB', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
}

/** The home-series pooled rate of a measured polygon, or null. */
export function homeSeriesPooled(polygon: FlaggedPolygonRecord): SeriesPooledRecord | null {
  const home = polygon.goff_series.find((series) => series.home_series);
  return home?.pooled ?? null;
}

/** "20 Jun → 23 Aug 2026" style window label for the provenance header. */
export function formatWindow(startDate: string, endDate: string): string {
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const read = (value: string): { day: number; month: string; year: string } | null => {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (!match) return null;
    return {
      day: Number(match[3]),
      month: months[Number(match[2]) - 1] ?? '',
      year: match[1] ?? '',
    };
  };
  const start = read(startDate);
  const end = read(endDate);
  if (!start || !end) return `${startDate} to ${endDate}`;
  return `${start.day} ${start.month} → ${end.day} ${end.month} ${end.year}`;
}
