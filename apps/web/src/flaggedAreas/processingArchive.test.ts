/**
 * Guards the static processing archive. Every number asserted here was
 * read from the verified sources listed in processingArchive.ts
 * (master-validation events CSV, event-inventory-v1.0.md,
 * event-verdicts-v1.0.md, the exploratory summary and per-place
 * analysis files) and cross-checked against the run artifacts. If an
 * entry is ever edited, these tests fail loudly instead of silently
 * showing an invented run id, window, or flag count.
 */
import { describe, expect, it } from 'vitest';
import {
  PROCESSING_ARCHIVE,
  archiveEntryForPlace,
  entriesByKind,
  entriesWithMarkers,
  entriesWithoutMarkers,
  flaggedAreasUrl,
  githubRunUrl,
} from './processingArchive';

describe('processing archive', () => {
  it('lists 13 runs: 7 program, then 6 exploratory, in that order', () => {
    expect(PROCESSING_ARCHIVE).toHaveLength(13);
    expect(entriesByKind('PROGRAM')).toHaveLength(7);
    expect(entriesByKind('EXPLORATORY')).toHaveLength(6);
    expect(PROCESSING_ARCHIVE.slice(0, 7).every((entry) => entry.kind === 'PROGRAM')).toBe(true);
    expect(PROCESSING_ARCHIVE.slice(7).every((entry) => entry.kind === 'EXPLORATORY')).toBe(true);
    const ids = PROCESSING_ARCHIVE.map((entry) => entry.id);
    expect(new Set(ids).size).toBe(13);
  });

  it('records the program runs with their verified run ids, windows and flag counts', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    const langtang = byId.get('langtang-fd23');
    expect(langtang?.runLabel).toBe('FD-23');
    expect(langtang?.githubRunId).toBe(47095445346);
    expect([langtang?.windowStart, langtang?.windowEnd]).toEqual(['2026-06-20', '2026-08-20']);
    expect([langtang?.flaggedCount, langtang?.measuredCount]).toEqual([46, 46]);

    const fd24 = byId.get('budhi-fd24');
    expect(fd24?.githubRunId).toBe(47155273232);
    expect([fd24?.windowStart, fd24?.windowEnd]).toEqual(['2026-08-08', '2026-09-30']);
    expect([fd24?.flaggedCount, fd24?.measuredCount]).toEqual([13, 10]);

    const fd27 = byId.get('budhi-fd27');
    expect(fd27?.githubRunId).toBe(47548484504);
    expect([fd27?.flaggedCount, fd27?.measuredCount]).toEqual([13, 13]);

    const fd28 = byId.get('budhi-fd28');
    expect(fd28?.githubRunId).toBe(47563465963);
    expect([fd28?.flaggedCount, fd28?.measuredCount]).toEqual([1, 1]);
    expect(fd28?.rateRange).toBe('243.07 ± 5.11 mm/day');

    const spitze = byId.get('spitze-stei-fd25');
    expect(spitze?.githubRunId).toBe(47172934332);
    expect([spitze?.windowStart, spitze?.windowEnd]).toEqual(['2026-06-19', '2026-08-07']);
    expect([spitze?.flaggedCount, spitze?.measuredCount]).toEqual([0, 0]);

    const brienz = byId.get('brienz-fd26');
    expect(brienz?.githubRunId).toBe(47548454334);
    expect([brienz?.flaggedCount, brienz?.measuredCount]).toEqual([0, 0]);

    const mizhirgi = byId.get('mizhirgi-fd29');
    expect(mizhirgi?.githubRunId).toBe(48496892946);
    expect([mizhirgi?.windowStart, mizhirgi?.windowEnd]).toEqual(['2026-06-17', '2026-09-05']);
    expect([mizhirgi?.flaggedCount, mizhirgi?.measuredCount]).toEqual([0, 0]);
  });

  it('records the exploratory runs with their verified run ids, windows and flag counts', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    const iliamna = byId.get('iliamna-48');
    expect(iliamna?.runLabel).toBe('#48');
    expect(iliamna?.githubRunId).toBe(48536578326);
    expect([iliamna?.windowStart, iliamna?.windowEnd]).toEqual(['2026-08-18', '2026-10-20']);
    expect([iliamna?.flaggedCount, iliamna?.measuredCount]).toEqual([4, 4]);
    expect(iliamna?.rateRange).toBe('449–576 mm/day');

    const weisshorn = byId.get('weisshorn-49');
    expect(weisshorn?.githubRunId).toBe(48542204194);
    expect([weisshorn?.windowStart, weisshorn?.windowEnd]).toEqual(['2026-08-19', '2026-10-21']);
    expect([weisshorn?.flaggedCount, weisshorn?.measuredCount]).toEqual([4, 4]);

    const humantay = byId.get('humantay-50');
    expect(humantay?.githubRunId).toBe(48550347697);
    expect([humantay?.flaggedCount, humantay?.measuredCount]).toEqual([2, 2]);

    const devastator = byId.get('devastator-creek-51');
    expect(devastator?.githubRunId).toBe(48561489156);
    expect([devastator?.windowStart, devastator?.windowEnd]).toEqual(['2026-08-17', '2026-10-19']);
    expect([devastator?.flaggedCount, devastator?.measuredCount]).toEqual([2, 2]);

    const sintaphuchhu = byId.get('sintaphuchhu-52');
    expect(sintaphuchhu?.githubRunId).toBe(48573535765);
    expect([sintaphuchhu?.windowStart, sintaphuchhu?.windowEnd]).toEqual(['2026-08-14', '2026-10-16']);
    expect([sintaphuchhu?.flaggedCount, sintaphuchhu?.measuredCount]).toEqual([0, 0]);

    const shintaphu = byId.get('shintaphu-tsho-53');
    expect(shintaphu?.githubRunId).toBe(48585884940);
    expect([shintaphu?.flaggedCount, shintaphu?.measuredCount]).toEqual([1, 1]);
    expect(shintaphu?.rateRange).toBe('94.18 ± 4.11 mm/day');
  });

  it('links every entry to its GitHub run and only flagged places to a viewer', () => {
    for (const entry of PROCESSING_ARCHIVE) {
      expect(githubRunUrl(entry.githubRunId)).toBe(
        `https://github.com/moshiour0/SARGuardian-Monorepo/actions/runs/${entry.githubRunId}`,
      );
    }
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    expect(flaggedAreasUrl(byId.get('langtang-fd23')!)).toBe('/flagged-areas?place=langtang');
    expect(flaggedAreasUrl(byId.get('budhi-fd28')!)).toBe('/flagged-areas?place=budhi-fd28');
    expect(flaggedAreasUrl(byId.get('iliamna-48')!)).toBe('/flagged-areas?place=iliamna');
    // Zero-flag places have no viewer and say so.
    for (const id of ['spitze-stei-fd25', 'brienz-fd26', 'mizhirgi-fd29', 'sintaphuchhu-52']) {
      const entry = byId.get(id)!;
      expect(flaggedAreasUrl(entry)).toBeNull();
      expect(entry.polygonsNote).toContain('zero flagged polygons');
    }
    // Devastator Creek has flags but no collapse marker — it still has a viewer.
    expect(flaggedAreasUrl(byId.get('devastator-creek-51')!)).toBe(
      '/flagged-areas?place=devastator-creek',
    );
  });

  it('never claims a prediction, a calibrated threshold, or a warned collapse', () => {
    const serialized = JSON.stringify(PROCESSING_ARCHIVE);
    expect(serialized.toLowerCase()).not.toContain('predict');
    expect(serialized.toLowerCase()).not.toContain('calibrated');
    expect(serialized.toLowerCase()).not.toContain('warned');
    expect(serialized).not.toContain('flagged before the collapse');
    for (const entry of PROCESSING_ARCHIVE) {
      expect(entry.measuredCount).toBeLessThanOrEqual(entry.flaggedCount);
    }
  });

  it('places 11 markers and lists exactly 2 places without one, with reasons', () => {
    expect(entriesWithMarkers(PROCESSING_ARCHIVE)).toHaveLength(11);
    const without = entriesWithoutMarkers(PROCESSING_ARCHIVE);
    expect(without.map((entry) => entry.id)).toEqual(['brienz-fd26', 'devastator-creek-51']);
    for (const entry of without) {
      expect(entry.marker).toBeNull();
      expect(entry.markerStatus).toBe('NONE');
      expect(entry.markerNote.length).toBeGreaterThan(10);
    }
  });

  it('finds the archive entry for a flagged-areas place by slug', () => {
    // The flagged-areas page reads its collapse marker from this entry
    // only — the lookup must never invent a point.
    const langtang = archiveEntryForPlace('langtang');
    expect(langtang?.runLabel).toBe('FD-23');
    expect(langtang?.marker).toEqual({ lat: 28.29041, lng: 85.52985 });
    // Devastator Creek has a viewer but no collapse marker.
    const devastator = archiveEntryForPlace('devastator-creek');
    expect(devastator?.runLabel).toBe('#51');
    expect(devastator?.marker).toBeNull();
    expect(archiveEntryForPlace('no-such-place')).toBeNull();
  });
});
