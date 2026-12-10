/**
 * Guards the ?place= registry for the flagged-areas page: nine places
 * (Langtang plus the eight with polygon files), Langtang as the
 * default, and unknown values falling back to Langtang so every
 * existing link keeps showing exactly what it showed before.
 */
import { describe, expect, it } from 'vitest';
import { FLAGGED_AREAS_PLACES, resolveFlaggedAreasPlace } from './flaggedAreasPlaces';
import { PROCESSING_ARCHIVE } from './processingArchive';

describe('flagged-areas places', () => {
  it('registers nine places with a unique slug each', () => {
    expect(FLAGGED_AREAS_PLACES).toHaveLength(9);
    const slugs = FLAGGED_AREAS_PLACES.map((place) => place.slug);
    expect(new Set(slugs).size).toBe(9);
    expect(FLAGGED_AREAS_PLACES[0].slug).toBe('langtang');
    expect(FLAGGED_AREAS_PLACES[0].isLangtang).toBe(true);
    expect(FLAGGED_AREAS_PLACES.slice(1).every((place) => !place.isLangtang)).toBe(true);
  });

  it('resolves ?place= and falls back to Langtang for missing or unknown values', () => {
    expect(resolveFlaggedAreasPlace('').slug).toBe('langtang');
    expect(resolveFlaggedAreasPlace('?place=budhi-fd28').slug).toBe('budhi-fd28');
    expect(resolveFlaggedAreasPlace('?place=weisshorn').slug).toBe('weisshorn');
    expect(resolveFlaggedAreasPlace('?place=WEISSHORN').slug).toBe('weisshorn');
    expect(resolveFlaggedAreasPlace('?place=nowhere').slug).toBe('langtang');
    expect(resolveFlaggedAreasPlace('?place=langtang').data.provenance.run_id).toBe(47095445346);
  });

  it('matches every place to its archive entry: run, window, counts', () => {
    for (const place of FLAGGED_AREAS_PLACES) {
      const entry = PROCESSING_ARCHIVE.find((item) => item.placeSlug === place.slug)!;
      expect(place.data.provenance.run_id).toBe(entry.githubRunId);
      expect(place.data.provenance.window.start_date).toBe(entry.windowStart);
      expect(place.data.provenance.window.end_date).toBe(entry.windowEnd);
      expect(place.data.provenance.counts.polygons).toBe(entry.flaggedCount);
      expect(place.data.provenance.counts.measured).toBe(entry.measuredCount);
      expect(place.runUrl).toBe(
        `https://github.com/moshiour0/SARGuardian-Monorepo/actions/runs/${entry.githubRunId}`,
      );
      expect(place.data.polygons).toHaveLength(entry.flaggedCount);
    }
  });

  it('keeps every non-Langtang place honest: not calibrated, movement not confirmed', () => {
    for (const place of FLAGGED_AREAS_PLACES.slice(1)) {
      expect(place.data.provenance.flagging_policy_status).toBe('NOT_CALIBRATED');
      expect(place.data.provenance.honesty.movement_confirmed).toBe(false);
      expect(place.data.provenance.honesty.hazard_detected).toBe(false);
    }
  });
});
