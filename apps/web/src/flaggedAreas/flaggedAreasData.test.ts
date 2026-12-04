/**
 * Guards the generated flagged-areas data file. Every number asserted here
 * was read from the real run #16 artifact files (stage2-result.json and
 * candidates.geojson) and cross-checked against the §4 verdict in the work
 * log. If the file is ever regenerated from different inputs, these tests
 * fail loudly instead of silently showing invented numbers.
 */
import { describe, expect, it } from 'vitest';
import rawData from '../data/langtangRun46733755242FlaggedAreas.json';
import type { FlaggedAreasFile } from './flaggedAreaMath';

const data = rawData as unknown as FlaggedAreasFile;

describe('run #16 flagged-areas data file', () => {
  it('records its provenance: run, science revision, policy, window, artifact', () => {
    expect(data.schema_version).toBe('sarguardian-flagged-areas/1.0');
    expect(data.provenance.run_id).toBe(46733755242);
    expect(data.provenance.job_id).toBe('63a99fe5-646f-406d-ba0a-a23fe08c14de');
    expect(data.provenance.science_revision).toBe('006d4cd1485cf80e509eaf8717c12e9c6390ac09');
    expect(data.provenance.science_revision_short).toBe('006d4cd');
    expect(data.provenance.flagging_policy_version).toBe('1.0');
    expect(data.provenance.flagging_policy_status).toBe('UNCALIBRATED_EXPLORATORY');
    expect(data.provenance.stage2_status).toBe('COMPLETED_WITH_INVALID_POLYGONS');
    expect(data.provenance.window).toEqual({ start_date: '2026-06-20', end_date: '2026-08-23' });
    expect(data.provenance.artifact_sha256).toBe(
      '8ea4c9a88155f8f967c02e6f359e35a893d7e34b1589c7bc90a0dc24c38a3343',
    );
    expect(data.provenance.honesty.movement_confirmed).toBe(false);
    expect(data.provenance.honesty.hazard_detected).toBe(false);
  });

  it('holds 60 polygons: 45 measured, 15 invalid, each with a unique id', () => {
    expect(data.polygons).toHaveLength(60);
    expect(data.provenance.counts).toEqual({ polygons: 60, measured: 45, invalid: 15 });
    const measured = data.polygons.filter((polygon) => polygon.status === 'MEASURED');
    const invalid = data.polygons.filter((polygon) => polygon.status === 'INVALID_FLAGGED_POLYGON');
    expect(measured).toHaveLength(45);
    expect(invalid).toHaveLength(15);
    const ids = data.polygons.map((polygon) => polygon.candidate_id);
    expect(new Set(ids).size).toBe(60);
    for (const polygon of invalid) {
      expect(polygon.error).toBe('FLAGGED_POLYGON_MUST_HAVE_EXACTLY_ONE_RING');
      expect(polygon.goff_series).toHaveLength(0);
    }
    for (const polygon of measured) {
      expect(polygon.goff_series.filter((series) => series.home_series)).toHaveLength(1);
      // GUNW velocity is withheld for every polygon: 267 series for want
      // of a compatible repeated network, 3 series for want of enough
      // epochs (WITHHELD_TOO_FEW_EPOCHS). No GUNW velocity exists anywhere.
      expect(polygon.gunw_status.length).toBeGreaterThan(0);
      expect(polygon.gunw_status.every((status) => status.startsWith('WITHHELD'))).toBe(true);
    }
  });

  it('reproduces the three headline polygons exactly', () => {
    const byId = new Map(data.polygons.map((polygon) => [polygon.candidate_id, polygon]));
    // Largest rate in the run — artifact-scale, not credible ground motion.
    const c015 = byId.get('GOFF_PR_P05023_D048_F074_BW2000_SH-C015');
    const c015Home = c015?.goff_series.find((series) => series.home_series)?.pooled;
    expect(c015Home?.rate_mm_day).toBeCloseTo(9256.603311358655, 6);
    expect(c015Home?.ci_95pct_mm_day[0]).toBeCloseTo(6311.322233128888, 4);
    expect(c015Home?.ci_95pct_mm_day[1]).toBeCloseTo(12201.88438958842, 4);
    expect(c015Home?.pair_count).toBe(2);
    // Only candidate on the Langtang track.
    const d149 = byId.get('GOFF_PR_P05023_D149_F074_BW2000_SH-C001');
    const d149Home = d149?.goff_series.find((series) => series.home_series)?.pooled;
    expect(d149Home?.rate_mm_day).toBeCloseTo(158.2515260112443, 6);
    expect(d149Home?.ci_95pct_mm_day[0]).toBeCloseTo(148.3075239570285, 4);
    expect(d149Home?.ci_95pct_mm_day[1]).toBeCloseTo(168.19552806546008, 4);
    expect(d149Home?.pair_count).toBe(2);
    expect(d149?.centroid).toEqual({ lon: 85.312458, lat: 28.285874 });
    // The pair breakdown behind the D149 pooled rate.
    const d149Pairs = d149?.goff_series.find((series) => series.home_series)?.pairs ?? [];
    expect(d149Pairs.map((pair) => [pair.product_id, pair.status])).toEqual([
      ['GOFF-005', 'BELOW_FLOOR'],
      ['GOFF-011', 'INSUFFICIENT_INSIDE_SUPPORT'],
      ['GOFF-023', 'MEASURED'],
    ]);
    expect(d149Pairs[2]?.interval_rate_mm_day).toBeCloseTo(159.3463825833927, 6);
    // C003 home pooled — the value the estimator test reproduces.
    const c003 = byId.get('GOFF_PR_P05023_D048_F074_BW2000_SH-C003');
    const c003Home = c003?.goff_series.find((series) => series.home_series)?.pooled;
    expect(c003Home?.rate_mm_day).toBeCloseTo(79.78575827266928, 6);
    expect(c003Home?.standard_error_mm_day).toBeCloseTo(10.71950262306728, 6);
  });

  it('holds real, closed, in-area geometries and honest interpretations', () => {
    for (const polygon of data.polygons) {
      expect(polygon.geometry.type).toBe('Polygon');
      // Run #16 predates multi-ring support: every recorded geometry
      // is a Polygon. The narrowing below is for the type checker only;
      // the expect above is what guards the data.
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
});
