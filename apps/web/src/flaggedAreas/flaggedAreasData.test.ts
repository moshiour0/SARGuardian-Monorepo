/**
 * Guards the generated flagged-areas data file. Every number asserted here
 * was read from the real run #23 artifact files (the Stage-2 acceptance
 * re-run over stored FD-23 inputs with the multi-ring fix, PR #26, and
 * candidates.geojson) and cross-checked against the work log. If the file
 * is ever regenerated from different inputs, these tests fail loudly
 * instead of silently showing invented numbers.
 */
import { describe, expect, it } from 'vitest';
import rawData from '../data/langtangRun47095445346FlaggedAreas.json';
import type { FlaggedAreasFile } from './flaggedAreaMath';

const data = rawData as unknown as FlaggedAreasFile;

describe('run #23 flagged-areas data file', () => {
  it('records its provenance: run, science revision, policy, window, artifact', () => {
    expect(data.schema_version).toBe('sarguardian-flagged-areas/1.0');
    expect(data.provenance.run_id).toBe(47095445346);
    expect(data.provenance.job_id).toBe('39b50003-6861-484c-81ab-1ff8dfd739ca');
    expect(data.provenance.science_revision).toBe('006d4cd1485cf80e509eaf8717c12e9c6390ac09');
    expect(data.provenance.science_revision_short).toBe('006d4cd');
    expect(data.provenance.flagging_policy_version).toBe('2.0');
    expect(data.provenance.flagging_policy_status).toBe('NOT_CALIBRATED');
    expect(data.provenance.previous_filename).toBe(
      'langtangRun46733755242FlaggedAreas.json',
    );
    expect(data.provenance.stage2_status).toBe('COMPLETED');
    expect(data.provenance.window).toEqual({ start_date: '2026-06-20', end_date: '2026-08-20' });
    expect(data.provenance.artifact_sha256).toBe(
      'f1d48732a25481be50f593acedd32b559ed4010b1ed092a9b706462d6431a5c9',
    );
    expect(data.provenance.honesty.movement_confirmed).toBe(false);
    expect(data.provenance.honesty.hazard_detected).toBe(false);
  });

  it('holds 46 polygons: 46 measured, 0 invalid, each with a unique id', () => {
    expect(data.polygons).toHaveLength(46);
    expect(data.provenance.counts).toEqual({ polygons: 46, measured: 46, invalid: 0 });
    const measured = data.polygons.filter((polygon) => polygon.status === 'MEASURED');
    const invalid = data.polygons.filter((polygon) => polygon.status === 'INVALID_FLAGGED_POLYGON');
    expect(measured).toHaveLength(46);
    expect(invalid).toHaveLength(0);
    const ids = data.polygons.map((polygon) => polygon.candidate_id);
    expect(new Set(ids).size).toBe(46);
    for (const polygon of measured) {
      expect(polygon.error).toBeNull();
      expect(polygon.goff_series.filter((series) => series.home_series)).toHaveLength(1);
      // GUNW velocity is withheld for every polygon: 269 series for want
      // of a compatible repeated network, 7 series withheld outright.
      // No GUNW velocity exists anywhere.
      expect(polygon.gunw_status.length).toBeGreaterThan(0);
      expect(polygon.gunw_status.every((status) => status.startsWith('WITHHELD'))).toBe(true);
    }
  });

  it('reproduces the headline polygons exactly', () => {
    const byId = new Map(data.polygons.map((polygon) => [polygon.candidate_id, polygon]));
    // Fastest home rate in the run.
    const c011 = byId.get('GOFF_PR_P05023_D048_F074_BW2000_SH-C011');
    const c011Home = c011?.goff_series.find((series) => series.home_series)?.pooled;
    expect(c011Home?.rate_mm_day).toBeCloseTo(288.4991670843136, 6);
    expect(c011Home?.ci_95pct_mm_day[0]).toBeCloseTo(279.9971296776532, 4);
    expect(c011Home?.ci_95pct_mm_day[1]).toBeCloseTo(297.00120449097403, 4);
    expect(c011Home?.pair_count).toBe(2);
    // Second fastest home rate in the run.
    const c012 = byId.get('GOFF_PR_P05023_D048_F074_BW2000_SH-C012');
    const c012Home = c012?.goff_series.find((series) => series.home_series)?.pooled;
    expect(c012Home?.rate_mm_day).toBeCloseTo(218.12747703690158, 6);
    expect(c012Home?.ci_95pct_mm_day[0]).toBeCloseTo(202.51960083358884, 4);
    expect(c012Home?.ci_95pct_mm_day[1]).toBeCloseTo(233.73535324021432, 4);
    expect(c012Home?.pair_count).toBe(2);
    // C009 home pooled — the pre-collapse flag, bit-identical to run #16.
    const c009 = byId.get('GOFF_PR_P05023_A098_F016_BW4000_SH-C009');
    const c009Home = c009?.goff_series.find((series) => series.home_series)?.pooled;
    expect(c009Home?.rate_mm_day).toBeCloseTo(142.4220467633146, 6);
    expect(c009Home?.standard_error_mm_day).toBeCloseTo(3.943261689435416, 6);
    expect(c009Home?.ci_95pct_mm_day[0]).toBeCloseTo(134.69325385202117, 4);
    expect(c009Home?.ci_95pct_mm_day[1]).toBeCloseTo(150.15083967460802, 4);
    expect(c009Home?.pair_count).toBe(4);
    expect(c009?.centroid).toEqual({ lon: 85.531396, lat: 28.291137 });
    // Fastest of the 15 areas the multi-ring fix newly measured.
    const c007 = byId.get('GOFF_PR_P05023_D048_F074_BW2000_SH-C007');
    const c007Home = c007?.goff_series.find((series) => series.home_series)?.pooled;
    expect(c007Home?.rate_mm_day).toBeCloseTo(125.25659916453645, 6);
    expect(c007Home?.ci_95pct_mm_day[0]).toBeCloseTo(89.78013897708485, 4);
    expect(c007Home?.ci_95pct_mm_day[1]).toBeCloseTo(160.73305935198806, 4);
    expect(c007Home?.pair_count).toBe(2);
    // Fastest newly measured area on the ascending track.
    const c011a = byId.get('GOFF_PR_P05023_A098_F016_BW4000_SH-C011');
    const c011aHome = c011a?.goff_series.find((series) => series.home_series)?.pooled;
    expect(c011aHome?.rate_mm_day).toBeCloseTo(117.5574100682085, 6);
    expect(c011aHome?.ci_95pct_mm_day[0]).toBeCloseTo(104.70942746732639, 4);
    expect(c011aHome?.ci_95pct_mm_day[1]).toBeCloseTo(130.4053926690906, 4);
    expect(c011aHome?.pair_count).toBe(4);
    // The D149-track candidate (11 px, 158.25 mm/day in run #16) and the
    // artifact-scale D048 C015 (9,256.60 mm/day in run #16) are not in
    // this run: the v2.0 screen never flagged them.
    expect(byId.has('GOFF_PR_P05023_D149_F074_BW2000_SH-C001')).toBe(false);
    expect(byId.has('GOFF_PR_P05023_D048_F074_BW2000_SH-C015')).toBe(false);
  });

  it('holds real, closed, in-area geometries and honest interpretations', () => {
    // 31 single-ring, 8 two-ring, 2 three-ring, 1 four-ring, 3 five-ring,
    // 1 six-ring — the 15 multi-ring polygons are the ones Stage 2
    // could not measure before the multi-ring fix (PR #26).
    const ringCounts = data.polygons.map((polygon) => {
      if (polygon.geometry.type !== 'Polygon') return 0;
      return polygon.geometry.coordinates.length;
    });
    expect(ringCounts.filter((count) => count === 1)).toHaveLength(31);
    expect(ringCounts.filter((count) => count > 1)).toHaveLength(15);
    expect(Math.max(...ringCounts)).toBe(6);
    for (const polygon of data.polygons) {
      expect(polygon.geometry.type).toBe('Polygon');
      // The narrowing below is for the type checker only; the expect
      // above is what guards the data.
      if (polygon.geometry.type !== 'Polygon') {
        continue;
      }
      expect(polygon.geometry.coordinates.length).toBeGreaterThanOrEqual(1);
      for (const ring of polygon.geometry.coordinates) {
        expect(ring.length).toBeGreaterThanOrEqual(4);
        expect(ring[0]).toEqual(ring[ring.length - 1]);
        for (const [lon, lat] of ring) {
          expect(lon).toBeGreaterThanOrEqual(85);
          expect(lon).toBeLessThanOrEqual(86);
          expect(lat).toBeGreaterThanOrEqual(28);
          expect(lat).toBeLessThanOrEqual(29);
        }
      }
      expect(polygon.interpretation).toBe(
        'AOI-wide offset-anomaly review candidate; not a confirmed displacement or hazard',
      );
      expect(polygon.area_km2).toBeGreaterThan(0);
      expect(polygon.pairs_with_candidate).toBe(2);
    }
  });

  it('never mixes GOFF and GUNW: every GUNW entry is withheld, no GUNW velocity exists', () => {
    for (const polygon of data.polygons) {
      expect(polygon.gunw_status.every((status) => status.startsWith('WITHHELD'))).toBe(true);
    }
    const serialized = JSON.stringify(data);
    expect(serialized).not.toContain('gunw_velocity');
    expect(serialized).not.toContain('combined_rate');
  });

  it('does not present the old 9fcb543-era figures as this run’s result', () => {
    const serialized = JSON.stringify(data);
    expect(serialized).not.toContain('44.49');
    expect(serialized).not.toContain('3.708');
  });

  it('labels the candidate-list order: size order within series blocks, not a priority order', () => {
    // Roadmap ranking workstream: the only honest change until a ranking is
    // validated is to label the order that exists, next to the list.
    expect(data.candidate_list_order.rule).toBe(
      'Stage 1 component-size order within each series block (largest first)',
    );
    expect(data.candidate_list_order.series_blocks).toEqual([
      'GOFF_PR_P05023_D048_F074_BW2000_SH',
      'GOFF_PR_P05023_A098_F016_BW4000_SH',
    ]);
    expect(data.candidate_list_order.is_priority_order).toBe(false);
    expect(data.candidate_list_order.velocities_play_no_part_in_order).toBe(true);
    expect(data.candidate_list_order.note).toBe(
      'Candidates are listed in Stage 1 component-size order within each series block (largest first; D048 block, then A098 block). This order is NOT a priority order. Velocities are shown per candidate but play no part in the order.',
    );
    // The file order itself is that order: D048 block first (13 polygons,
    // pixels descending), then A098 block (33 polygons, pixels descending).
    const ids = data.polygons.map((polygon) => polygon.candidate_id);
    expect(ids.slice(0, 13).every((id) => id.includes('_D048_'))).toBe(true);
    expect(ids.slice(13).every((id) => id.includes('_A098_'))).toBe(true);
    const pixels = data.polygons.map((polygon) => polygon.pixels_approx);
    const d048Pixels = pixels.slice(0, 13);
    const a098Pixels = pixels.slice(13);
    expect([...d048Pixels].sort((a, b) => b - a)).toEqual(d048Pixels);
    expect([...a098Pixels].sort((a, b) => b - a)).toEqual(a098Pixels);
  });

  it('carries no rank, score, priority or Top-N field anywhere in the file', () => {
    const serialized = JSON.stringify(data);
    expect(serialized).not.toMatch(/"rank"/);
    expect(serialized).not.toMatch(/"score"/);
    expect(serialized).not.toMatch(/"priority"/);
    expect(serialized).not.toMatch(/"top_n"/i);
    expect(serialized).not.toContain('priority_score');
    for (const polygon of data.polygons) {
      expect(Object.keys(polygon)).not.toContain('rank');
      expect(Object.keys(polygon)).not.toContain('score');
      expect(Object.keys(polygon)).not.toContain('priority');
    }
  });
});
