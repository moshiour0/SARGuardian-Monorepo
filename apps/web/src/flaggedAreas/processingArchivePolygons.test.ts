/**
 * Guards the per-place flagged-areas data files. Each file was derived
 * from its run's Stage 2 result file + Stage 1 screen geojson with the
 * same derivation that reproduces the shipped Langtang file's polygons
 * exactly (verified: 46/46 deep-equal). Every number asserted here was
 * read from those source files or the per-place analysis files. If a
 * file is ever regenerated from different inputs, these tests fail
 * loudly instead of silently showing invented numbers.
 */
import { describe, expect, it } from 'vitest';
import budhiFd24Raw from './data/budhiGandakiFd24Run47155273232FlaggedAreas.json';
import budhiFd27Raw from './data/budhiGandakiFd27Run47548484504FlaggedAreas.json';
import budhiFd28Raw from './data/budhiGandakiFd28Run47563465963FlaggedAreas.json';
import iliamnaRaw from './data/iliamnaRun48536578326FlaggedAreas.json';
import weisshornRaw from './data/weisshornRun48542204194FlaggedAreas.json';
import humantayRaw from './data/humantayRun48550347697FlaggedAreas.json';
import devastatorCreekRaw from './data/devastatorCreekRun48561489156FlaggedAreas.json';
import shintaphuTshoRaw from './data/shintaphuTshoRun48585884940FlaggedAreas.json';
import { PROCESSING_ARCHIVE } from './processingArchive';
import type { FlaggedAreasFile } from './flaggedAreaMath';

const files: { slug: string; runId: number; data: FlaggedAreasFile }[] = [
  { slug: 'budhi-fd24', runId: 47155273232, data: budhiFd24Raw as unknown as FlaggedAreasFile },
  { slug: 'budhi-fd27', runId: 47548484504, data: budhiFd27Raw as unknown as FlaggedAreasFile },
  { slug: 'budhi-fd28', runId: 47563465963, data: budhiFd28Raw as unknown as FlaggedAreasFile },
  { slug: 'iliamna', runId: 48536578326, data: iliamnaRaw as unknown as FlaggedAreasFile },
  { slug: 'weisshorn', runId: 48542204194, data: weisshornRaw as unknown as FlaggedAreasFile },
  { slug: 'humantay', runId: 48550347697, data: humantayRaw as unknown as FlaggedAreasFile },
  { slug: 'devastator-creek', runId: 48561489156, data: devastatorCreekRaw as unknown as FlaggedAreasFile },
  { slug: 'shintaphu-tsho', runId: 48585884940, data: shintaphuTshoRaw as unknown as FlaggedAreasFile },
];

function homePooled(data: FlaggedAreasFile, candidateId: string) {
  const polygon = data.polygons.find((item) => item.candidate_id === candidateId);
  return polygon?.goff_series.find((series) => series.home_series)?.pooled ?? null;
}

describe('processing-archive polygon files', () => {
  it('matches the archive counts for all eight places with polygon files', () => {
    for (const { slug, runId, data } of files) {
      const entry = PROCESSING_ARCHIVE.find((item) => item.placeSlug === slug)!;
      expect(data.provenance.run_id).toBe(runId);
      expect(data.provenance.run_id).toBe(entry.githubRunId);
      expect(data.provenance.window.start_date).toBe(entry.windowStart);
      expect(data.provenance.window.end_date).toBe(entry.windowEnd);
      expect(data.provenance.counts.polygons).toBe(entry.flaggedCount);
      expect(data.provenance.counts.measured).toBe(entry.measuredCount);
      expect(data.provenance.counts.invalid).toBe(entry.flaggedCount - entry.measuredCount);
      expect(data.polygons).toHaveLength(entry.flaggedCount);
      const measured = data.polygons.filter((polygon) => polygon.status === 'MEASURED');
      const invalid = data.polygons.filter((polygon) => polygon.status === 'INVALID_FLAGGED_POLYGON');
      expect(measured).toHaveLength(entry.measuredCount);
      expect(invalid).toHaveLength(entry.flaggedCount - entry.measuredCount);
    }
  });

  it('keeps the Langtang file shape: schema, honesty block, closed in-area geometries', () => {
    for (const { data } of files) {
      expect(data.schema_version).toBe('sarguardian-flagged-areas/1.0');
      expect(data.provenance.flagging_policy_version).toBe('2.0');
      expect(data.provenance.flagging_policy_status).toBe('NOT_CALIBRATED');
      expect(data.provenance.science_revision_short).toBe('006d4cd');
      expect(data.provenance.honesty.movement_confirmed).toBe(false);
      expect(data.provenance.honesty.hazard_detected).toBe(false);
      expect(data.provenance.honesty.validation.length).toBeGreaterThan(20);
      expect(data.aoi_wkt.startsWith('POLYGON ((')).toBe(true);
      const ids = data.polygons.map((polygon) => polygon.candidate_id);
      expect(new Set(ids).size).toBe(ids.length);
      for (const polygon of data.polygons) {
        expect(polygon.geometry.type).toBe('Polygon');
        if (polygon.geometry.type !== 'Polygon') continue;
        expect(polygon.geometry.coordinates.length).toBeGreaterThanOrEqual(1);
        for (const ring of polygon.geometry.coordinates) {
          expect(ring.length).toBeGreaterThanOrEqual(4);
          expect(ring[0]).toEqual(ring[ring.length - 1]);
          for (const [lon, lat] of ring) {
            expect(lon).toBeGreaterThanOrEqual(-180);
            expect(lon).toBeLessThanOrEqual(180);
            expect(lat).toBeGreaterThanOrEqual(-90);
            expect(lat).toBeLessThanOrEqual(90);
          }
        }
        expect(polygon.interpretation).toBe(
          'AOI-wide offset-anomaly review candidate; not a confirmed displacement or hazard',
        );
        expect(polygon.area_km2).toBeGreaterThan(0);
        expect(polygon.pixels_approx).toBeGreaterThanOrEqual(12);
      }
    }
  });

  it('reproduces the verified home-series pooled rates from the Stage 2 records', () => {
    const iliamna = files.find((file) => file.slug === 'iliamna')!.data;
    expect(homePooled(iliamna, 'GOFF_PR_P05023_D015_F058_BW4000_SH-C001')?.rate_mm_day).toBeCloseTo(
      506.80721754998825,
      6,
    );
    expect(homePooled(iliamna, 'GOFF_PR_P05023_A078_F032_BW4000_SH-C002')?.rate_mm_day).toBeCloseTo(
      575.9528390539116,
      6,
    );
    const fd28 = files.find((file) => file.slug === 'budhi-fd28')!.data;
    expect(
      homePooled(fd28, 'GOFF_PR_P05023_A098_F016_BW4000_SH-C001')?.rate_mm_day,
    ).toBeCloseTo(243.07397835275586, 6);
    expect(
      homePooled(fd28, 'GOFF_PR_P05023_A098_F016_BW4000_SH-C001')?.standard_error_mm_day,
    ).toBeCloseTo(5.109268579083973, 6);
    const shintaphu = files.find((file) => file.slug === 'shintaphu-tsho')!.data;
    expect(homePooled(shintaphu, 'GOFF_PR_P05023_D019_F074_BW2000_SH-C001')?.rate_mm_day).toBeCloseTo(
      94.1835916444385,
      6,
    );
    const humantay = files.find((file) => file.slug === 'humantay')!.data;
    expect(homePooled(humantay, 'GOFF_PR_P05023_A147_F171_BW2000_SH-C001')?.rate_mm_day).toBeCloseTo(
      29.47267301620521,
      6,
    );
    const devastator = files.find((file) => file.slug === 'devastator-creek')!.data;
    expect(
      homePooled(devastator, 'GOFF_PR_P05023_A005_F027_BW4000_SH-C001')?.rate_mm_day,
    ).toBeCloseTo(11.004792529090514, 6);
  });

  it('uses the D037-track velocities for the Weisshorn D138 polygons, per the run analysis', () => {
    const weisshorn = files.find((file) => file.slug === 'weisshorn')!.data;
    // The analysis documents that all four velocities were measured on
    // the D037 series pairs; the D138-series rates for the same ground
    // stay in the file as cross-track measurements.
    expect(
      homePooled(weisshorn, 'GOFF_PR_P05023_D138_F065_BW2000_SH-C001')?.rate_mm_day,
    ).toBeCloseTo(397.14802607255734, 6);
    expect(
      homePooled(weisshorn, 'GOFF_PR_P05023_D138_F065_BW2000_SH-C002')?.rate_mm_day,
    ).toBeCloseTo(432.31893148096, 6);
    const d138c001 = weisshorn.polygons.find(
      (polygon) => polygon.candidate_id === 'GOFF_PR_P05023_D138_F065_BW2000_SH-C001',
    )!;
    const d138Home = d138c001.goff_series.find((series) => series.home_series)!;
    expect(d138Home.series_key).toEqual(['PR', '037', 'D', '065', '4000', 'SH', 'P05023']);
    const d138Own = d138c001.goff_series.find(
      (series) => series.series_key.join('-') === 'PR-138-D-065-2000-SH-P05023',
    )!;
    expect(d138Own.home_series).toBe(false);
    expect(d138Own.pooled?.rate_mm_day).toBeCloseTo(419.39829844085136, 6);
  });

  it('carries the candidate-list order the page renders, in the Langtang shape', () => {
    // The page renders data.candidate_list_order.note next to the list,
    // unconditionally, so every file must carry it — a file without it
    // crashes the page. The order is Stage 1 component-size order within
    // each series block, never a priority order.
    for (const { data } of files) {
      const order = data.candidate_list_order;
      expect(order.rule).toBe('Stage 1 component-size order within each series block (largest first)');
      expect(order.is_priority_order).toBe(false);
      expect(order.velocities_play_no_part_in_order).toBe(true);
      expect(order.note).toContain('This order is NOT a priority order.');
      // Series blocks are the distinct series in first-appearance order,
      // and pixels do not increase inside a block (largest first).
      const seen: string[] = [];
      for (const polygon of data.polygons) {
        // series_id is string | null in the type: Stage 2 leaves it null
        // for a polygon it could not measure. Every file here must carry
        // a real series (the FD-24 files restore it from the Stage 1
        // screen), so a null here is a data error, not a missing feature.
        const seriesId = polygon.series_id;
        expect(seriesId).not.toBeNull();
        if (seriesId === null) continue;
        expect(seriesId.length).toBeGreaterThan(0);
        if (!seen.includes(seriesId)) seen.push(seriesId);
      }
      expect(order.series_blocks).toEqual(seen);
      for (const series of seen) {
        const pixels = data.polygons
          .filter((polygon) => polygon.series_id === series)
          .map((polygon) => polygon.pixels_approx);
        const sorted = [...pixels].sort((a, b) => b - a);
        expect(pixels).toEqual(sorted);
      }
    }
    const fd24 = files.find((file) => file.slug === 'budhi-fd24')!.data;
    expect(fd24.candidate_list_order.note).toContain('three flagged polygons could not be measured');
    const fd28 = files.find((file) => file.slug === 'budhi-fd28')!.data;
    expect(fd28.candidate_list_order.series_blocks).toEqual([
      'GOFF_PR_P05023_A098_F016_BW4000_SH',
    ]);
  });

  it('gives FD-24’s invalid polygons no velocity and the multi-ring error', () => {
    const fd24 = files.find((file) => file.slug === 'budhi-fd24')!.data;
    const invalid = fd24.polygons.filter((polygon) => polygon.status === 'INVALID_FLAGGED_POLYGON');
    expect(invalid).toHaveLength(3);
    for (const polygon of invalid) {
      expect(polygon.goff_series).toHaveLength(0);
      expect(polygon.error).toBe('FLAGGED_POLYGON_MUST_HAVE_EXACTLY_ONE_RING');
      // Stage 2 leaves series_id blank for a multi-ring polygon, but the
      // Stage 1 screen assigns every candidate to a series — the series
      // is the candidate_id prefix, confirmed by the screen geojson.
      expect(polygon.series_id).toBe(polygon.candidate_id.replace(/-C\d+$/, ''));
    }
    const fd27 = files.find((file) => file.slug === 'budhi-fd27')!.data;
    expect(fd27.polygons.filter((polygon) => polygon.status === 'INVALID_FLAGGED_POLYGON')).toHaveLength(0);
  });

  it('never mixes GOFF and GUNW and never calls the thresholds calibrated', () => {
    for (const { data } of files) {
      for (const polygon of data.polygons) {
        expect(polygon.gunw_status.every((status) => status.startsWith('WITHHELD'))).toBe(true);
      }
      const serialized = JSON.stringify(data);
      expect(serialized).not.toContain('combined_rate');
      // The honest standing is NOT_CALIBRATED; the bare word must never
      // appear as a status value.
      expect(serialized).not.toContain('"CALIBRATED"');
    }
  });
});
