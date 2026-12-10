/**
 * Guards the collapse markers: their verified coordinates, their
 * standing (confirmed / approximate / derived / lake / none), the map
 * colours that distinguish them, and the popup content. A marker moves
 * only when a verified source moves it.
 */
import { describe, expect, it } from 'vitest';
import {
  PROCESSING_ARCHIVE,
  collapseMarkerInfoWindowHtml,
  collapseMarkerStyle,
  formatLatLng,
  markerStatusLabel,
  markerVisualKind,
} from './processingArchive';

describe('collapse markers', () => {
  it('puts the confirmed markers on their verified points', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    // Meena detachment point (also UNOSAT outline D).
    expect(byId.get('langtang-fd23')?.marker).toEqual({ lat: 28.29041, lng: 85.52985 });
    expect(byId.get('langtang-fd23')?.markerStatus).toBe('CONFIRMED');
    // Optically pinned Budhi scar centroid, shared by FD-24/27/28.
    for (const id of ['budhi-fd24', 'budhi-fd27', 'budhi-fd28']) {
      expect(byId.get(id)?.marker).toEqual({ lat: 28.55683, lng: 84.98073 });
      expect(byId.get(id)?.markerStatus).toBe('CONFIRMED');
    }
  });

  it('puts the approximate markers on their verified points', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    // Centroid of the digitised Rutschung polygon (monitored area, not a scar).
    expect(byId.get('spitze-stei-fd25')?.marker).toEqual({ lat: 46.482682, lng: 7.719955 });
    // Mt Mizhirgi peak.
    expect(byId.get('mizhirgi-fd29')?.marker).toEqual({ lat: 43.04417, lng: 43.14889 });
    // Summits / lake, no scar outline published.
    expect(byId.get('iliamna-48')?.marker).toEqual({ lat: 60.0319, lng: -153.0918 });
    expect(byId.get('weisshorn-49')?.marker).toEqual({ lat: 46.10167, lng: 7.71611 });
    expect(byId.get('humantay-50')?.marker).toEqual({ lat: -13.379, lng: -72.585 });
    for (const id of ['spitze-stei-fd25', 'mizhirgi-fd29', 'iliamna-48', 'weisshorn-49', 'humantay-50']) {
      expect(byId.get(id)?.markerStatus).toBe('APPROXIMATE');
    }
  });

  it('marks Sintaphuchhu derived and Shintaphu Tsho lake-only, never as a collapse point', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    const sintaphuchhu = byId.get('sintaphuchhu-52')!;
    expect(sintaphuchhu.marker).toEqual({ lat: 28.0635, lng: 89.7146 });
    expect(sintaphuchhu.markerStatus).toBe('DERIVED');
    expect(markerStatusLabel(sintaphuchhu)).toBe('Derived location (approximate)');
    const shintaphu = byId.get('shintaphu-tsho-53')!;
    expect(shintaphu.marker).toEqual({ lat: 28.1686, lng: 89.8529 });
    expect(shintaphu.markerStatus).toBe('LAKE');
    expect(markerStatusLabel(shintaphu)).toBe('Lake only — no collapse marker');
  });

  it('visually distinguishes confirmed, approximate and lake markers, and none for no-marker places', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    expect(markerVisualKind(byId.get('langtang-fd23')!)).toBe('confirmed');
    expect(markerVisualKind(byId.get('spitze-stei-fd25')!)).toBe('approximate');
    // Derived draws as approximate.
    expect(markerVisualKind(byId.get('sintaphuchhu-52')!)).toBe('approximate');
    expect(markerVisualKind(byId.get('shintaphu-tsho-53')!)).toBe('lake');
    expect(markerVisualKind(byId.get('brienz-fd26')!)).toBe('none');
    expect(markerVisualKind(byId.get('devastator-creek-51')!)).toBe('none');
    const confirmed = collapseMarkerStyle('confirmed')!;
    const approximate = collapseMarkerStyle('approximate')!;
    const lake = collapseMarkerStyle('lake')!;
    expect(confirmed.fillColor).not.toBe(approximate.fillColor);
    expect(confirmed.fillColor).not.toBe(lake.fillColor);
    expect(approximate.fillColor).not.toBe(lake.fillColor);
    expect(confirmed.label).toBe('Confirmed collapse point');
    expect(approximate.label).toBe('Approximate collapse area');
    expect(lake.label).toBe('Lake only — no collapse marker');
    expect(collapseMarkerStyle('none')).toBeNull();
  });

  it('labels every marker standing in plain words', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    expect(markerStatusLabel(byId.get('langtang-fd23')!)).toBe('Confirmed collapse point');
    expect(markerStatusLabel(byId.get('iliamna-48')!)).toBe('Approximate collapse area');
    expect(markerStatusLabel(byId.get('brienz-fd26')!)).toBe('No marker');
  });

  it('opens a popup with place, event date, marker standing + source, and the run link', () => {
    const byId = new Map(PROCESSING_ARCHIVE.map((entry) => [entry.id, entry]));
    const langtang = byId.get('langtang-fd23')!;
    const html = collapseMarkerInfoWindowHtml(langtang);
    expect(html).toContain('Langtang Lirung');
    expect(html).toContain('26 Aug 2026, 02:52:10 UTC');
    expect(html).toContain('Confirmed collapse point');
    expect(html).toContain('Meena detachment point');
    expect(html).toContain('https://github.com/moshiour0/SARGuardian-Monorepo/actions/runs/47095445346');
    const brienz = byId.get('brienz-fd26')!;
    expect(collapseMarkerInfoWindowHtml(brienz)).toContain('No marker');
  });

  it('formats coordinates with the hemisphere from the sign', () => {
    expect(formatLatLng(28.29041, 85.52985)).toBe('28.29041° N, 85.52985° E');
    expect(formatLatLng(-13.379, -72.585)).toBe('13.37900° S, 72.58500° W');
    expect(formatLatLng(60.0319, -153.0918)).toBe('60.03190° N, 153.09180° W');
  });
});
