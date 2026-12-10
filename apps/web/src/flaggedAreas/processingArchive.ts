/**
 * Static processing archive: every Find Displacements run the program has
 * screened for a landslide or glacier-collapse event, program and
 * exploratory, with its collapse marker (or the plain reason there is
 * none).
 *
 * Sources (re-read from the working files; cite them in code comments
 * where a number appears):
 * - ~/workspace/sarguardian-work/master-validation/deliverables/05-processing-outputs/master-validation-events.csv
 * - ~/workspace/sarguardian-work/roadmap-execution/ranking/event-inventory-v1.0.md
 * - ~/workspace/sarguardian-work/roadmap-execution/ranking/event-verdicts-v1.0.md
 * - ~/workspace/sarguardian-work/roadmap-execution/ranking/exploratory/summary-2026-12-10.md
 * - per-place exploratory/<place>-results/analysis.md + provenance.md
 *
 * Framing, kept throughout (owner rules):
 * - SARGuardian flags candidates for human review. It never predicts a
 *   collapse, and no entry says a place was "flagged before the
 *   collapse" — where the data predates the event, the wording is
 *   "visible in data collected before the collapse".
 * - Thresholds are NOT calibrated (system standing: NOT_CALIBRATED).
 *   No entry calls a rule calibrated.
 * - PROGRAM entries are program evidence; EXPLORATORY entries are
 *   marked EXPLORATORY and are NOT program evidence.
 * - Never invent a coordinate, flag count, rate, or collapse location.
 *   Where no verified point exists, the entry says so plainly and no
 *   marker is placed.
 */

export type ArchiveKind = 'PROGRAM' | 'EXPLORATORY';

/**
 * Collapse-marker standing. CONFIRMED: a published or optically pinned
 * point. APPROXIMATE: a real location (summit, lake, monitored area)
 * with no surveyed outline. DERIVED: computed from a nearby known
 * point, not surveyed. LAKE: the lake itself — a lake-only marker, not
 * a collapse marker. NONE: no marker is placed, and markerNote says why.
 */
export type MarkerStatus = 'CONFIRMED' | 'APPROXIMATE' | 'DERIVED' | 'LAKE' | 'NONE';

/** Visual marker group on the map. DERIVED draws as approximate. */
export type MarkerVisualKind = 'confirmed' | 'approximate' | 'lake' | 'none';

export type ProcessingArchiveEntry = {
  /** Stable slug, also used as the ?place= key where a viewer exists. */
  id: string;
  place: string;
  kind: ArchiveKind;
  /** FD-23 etc. for program runs, #48 etc. for exploratory runs. */
  runLabel: string;
  githubRunId: number;
  windowStart: string;
  windowEnd: string;
  flaggedCount: number;
  measuredCount: number;
  /** Short status line shown on the card. */
  status: string;
  /** Short verified rate summary, or null when no rate is quotable. */
  rateRange: string | null;
  /** Collapse marker, or null when no marker is placed. */
  marker: { lat: number; lng: number } | null;
  markerStatus: MarkerStatus;
  /** Where the marker point comes from (empty when there is no marker). */
  markerSource: string;
  /** Event date, or "No collapse — control site". */
  eventDate: string;
  /** What the marker means, or why there is no marker. */
  markerNote: string;
  /** ?place= slug for the flagged-areas view, or null when no viewer exists. */
  placeSlug: string | null;
  /** Shown instead of a viewer link when placeSlug is null. */
  polygonsNote: string | null;
};

export function githubRunUrl(githubRunId: number): string {
  return `https://github.com/moshiour0/SARGuardian-Monorepo/actions/runs/${githubRunId}`;
}

/** "28.29041° N, 85.52985° E" — hemispheres from the sign, never hard-coded. */
export function formatLatLng(lat: number, lng: number): string {
  const latText = `${Math.abs(lat).toFixed(5)}° ${lat >= 0 ? 'N' : 'S'}`;
  const lngText = `${Math.abs(lng).toFixed(5)}° ${lng >= 0 ? 'E' : 'W'}`;
  return `${latText}, ${lngText}`;
}

export function flaggedAreasUrl(entry: ProcessingArchiveEntry): string | null {
  return entry.placeSlug ? `/flagged-areas?place=${entry.placeSlug}` : null;
}

export const PROCESSING_ARCHIVE: ProcessingArchiveEntry[] = [
  {
    id: 'langtang-fd23',
    place: 'Langtang Lirung',
    kind: 'PROGRAM',
    runLabel: 'FD-23',
    githubRunId: 47095445346,
    windowStart: '2026-06-20',
    windowEnd: '2026-08-20',
    flaggedCount: 46,
    measuredCount: 46,
    status: 'Retrospective replay — PASS (retrospective gate), C009 sent for review',
    rateRange: null,
    marker: { lat: 28.29041, lng: 85.52985 },
    markerStatus: 'CONFIRMED',
    markerSource: 'Meena detachment point (also UNOSAT outline D, 1.9568 km²)',
    eventDate: '26 Aug 2026, 02:52:10 UTC',
    markerNote:
      '46/46 is the acceptance re-run under contract v1.1; the run’s own Stage 2 was 31 measured / 15 invalid under v1.0. Flagged-area rates are in the flagged-areas view; the C009 Known Place velocity (~206 mm/day) is a separate deep measurement.',
    placeSlug: 'langtang',
    polygonsNote: null,
  },
  {
    id: 'budhi-fd24',
    place: 'Budhi Gandaki (original AOI)',
    kind: 'PROGRAM',
    runLabel: 'FD-24',
    githubRunId: 47155273232,
    windowStart: '2026-08-08',
    windowEnd: '2026-09-30',
    flaggedCount: 13,
    measuredCount: 10,
    status: 'Retrospective replay — null on overlap (0 overlap with pinned scar)',
    rateRange: null,
    marker: { lat: 28.55683, lng: 84.98073 },
    markerStatus: 'CONFIRMED',
    markerSource: 'Optically pinned scar centroid (scar polygon 0.4286 km²)',
    eventDate: '11 Oct 2026 ~04:20 NPT (10 Oct 22:35 UTC)',
    markerNote:
      'Sah’s source location (4.07 km away, on a different slope) is not marked — it is the wrong slope.',
    placeSlug: 'budhi-fd24',
    polygonsNote: null,
  },
  {
    id: 'budhi-fd27',
    place: 'Budhi Gandaki (FD-24 re-run, original AOI)',
    kind: 'PROGRAM',
    runLabel: 'FD-27',
    githubRunId: 47548484504,
    windowStart: '2026-08-08',
    windowEnd: '2026-09-30',
    flaggedCount: 13,
    measuredCount: 13,
    status: 'Retrospective replay — null on overlap; multi-ring fix demonstrated',
    rateRange: null,
    marker: { lat: 28.55683, lng: 84.98073 },
    markerStatus: 'CONFIRMED',
    markerSource: 'Optically pinned scar centroid (scar polygon 0.4286 km²)',
    eventDate: '11 Oct 2026 ~04:20 NPT (10 Oct 22:35 UTC)',
    markerNote: 'Re-run of FD-24 on the same AOI. Same collapse marker as FD-24.',
    placeSlug: 'budhi-fd27',
    polygonsNote: null,
  },
  {
    id: 'budhi-fd28',
    place: 'Budhi Gandaki (corrected AOI, 11.6666 km²)',
    kind: 'PROGRAM',
    runLabel: 'FD-28',
    githubRunId: 47563465963,
    windowStart: '2026-08-08',
    windowEnd: '2026-09-30',
    flaggedCount: 1,
    measuredCount: 1,
    status: 'Retrospective replay — PASS (retrospective gate); new positive at Sah source',
    rateRange: '243.07 ± 5.11 mm/day',
    marker: { lat: 28.55683, lng: 84.98073 },
    markerStatus: 'CONFIRMED',
    markerSource: 'Optically pinned scar centroid (scar polygon 0.4286 km²)',
    eventDate: '11 Oct 2026 ~04:20 NPT (10 Oct 22:35 UTC)',
    markerNote:
      'Post-hoc corrected AOI — not a blind discovery. The flag is 0% on Face B rock, 90.4% inside the Sah release union, on glacier ice.',
    placeSlug: 'budhi-fd28',
    polygonsNote: null,
  },
  {
    id: 'spitze-stei-fd25',
    place: 'Spitze Stei',
    kind: 'PROGRAM',
    runLabel: 'FD-25',
    githubRunId: 47172934332,
    windowStart: '2026-06-19',
    windowEnd: '2026-08-07',
    flaggedCount: 0,
    measuredCount: 0,
    status: 'Total null',
    rateRange: null,
    marker: { lat: 46.482682, lng: 7.719955 },
    markerStatus: 'APPROXIMATE',
    markerSource:
      'Centroid of digitised Rutschung polygon (0.4511 km²) from the Kandersteg municipality map',
    eventDate: '8 Aug 2026 ~13:30 local (~11:30 UTC)',
    markerNote:
      'The polygon is the monitored Rutschung area, not a scar outline. Known Place velocity is reference-dependent (14.7 / 14.0 / 29.0 mm/day) — no single velocity is quotable.',
    placeSlug: null,
    polygonsNote: 'No flagged polygons — nothing to show on the flagged-areas map.',
  },
  {
    id: 'brienz-fd26',
    place: 'Brienz / Brinzauls',
    kind: 'PROGRAM',
    runLabel: 'FD-26',
    githubRunId: 47548454334,
    windowStart: '2026-08-08',
    windowEnd: '2026-09-30',
    flaggedCount: 0,
    measuredCount: 0,
    status: 'Pre-registered null confirmed (protocol v1.0, frozen 2026-12-05)',
    rateRange: null,
    marker: null,
    markerStatus: 'NONE',
    markerSource: '',
    eventDate: 'No collapse — control site',
    markerNote:
      'No marker: no collapse at this control site. The pre-registered target box (9.57–9.62 E, 46.665–46.695 N) is the authors’ construction, not a published outline.',
    placeSlug: null,
    polygonsNote: 'No flagged polygons — nothing to show on the flagged-areas map.',
  },
  {
    id: 'mizhirgi-fd29',
    place: 'Mizhirgi / Bezengi',
    kind: 'PROGRAM',
    runLabel: 'FD-29',
    githubRunId: 48496892946,
    windowStart: '2026-06-17',
    windowEnd: '2026-09-05',
    flaggedCount: 0,
    measuredCount: 0,
    status: 'Total null — per-event verdict FAIL (diagnosis: no flag)',
    rateRange: null,
    marker: { lat: 43.04417, lng: 43.14889 },
    markerStatus: 'APPROXIMATE',
    markerSource: 'Mt Mizhirgi peak; break-off ~4,900 m, strip ~240 m wide, northern slopes',
    eventDate: '6 Sep 2026 ~17:00 local (~14:00 UTC)',
    markerNote: 'Point + extent only — no vector outline exists.',
    placeSlug: null,
    polygonsNote: 'No flagged polygons — nothing to show on the flagged-areas map.',
  },
  {
    id: 'iliamna-48',
    place: 'Iliamna, Alaska',
    kind: 'EXPLORATORY',
    runLabel: '#48',
    githubRunId: 48536578326,
    windowStart: '2026-08-18',
    windowEnd: '2026-10-20',
    flaggedCount: 4,
    measuredCount: 4,
    status: 'Exploratory screening — 4 flags, all 100% on glacier ice',
    rateRange: '449–576 mm/day',
    marker: { lat: 60.0319, lng: -153.0918 },
    markerStatus: 'APPROXIMATE',
    markerSource: 'Iliamna summit; avalanche on the northeast flank (Lateral Glacier)',
    eventDate: '13 Nov 2026, 04:37 AKST (13:37 UTC)',
    markerNote:
      'No scar outline published, so no flag can be tied to the avalanche source. Window ends 20 Oct, 24 days before the avalanche. The run conclusion was FAILURE only at final dashboard assembly (duplicate GUNW export basename clash); all product jobs succeeded and the bundle is readable.',
    placeSlug: 'iliamna',
    polygonsNote: null,
  },
  {
    id: 'weisshorn-49',
    place: 'Weisshorn, Switzerland',
    kind: 'EXPLORATORY',
    runLabel: '#49',
    githubRunId: 48542204194,
    windowStart: '2026-08-19',
    windowEnd: '2026-10-21',
    flaggedCount: 4,
    measuredCount: 4,
    status: 'Exploratory screening — 4 flags, all 100% on Bisgletscher',
    rateRange: '289–432 mm/day',
    marker: { lat: 46.10167, lng: 7.71611 },
    markerStatus: 'APPROXIMATE',
    markerSource: 'Weisshorn summit; east face, Bisgletscher area',
    eventDate: 'Final block 24 Nov 2026',
    markerNote:
      'One inventory line says 25 Nov 2026. No published source outline. The flags are the glacier moving, not the monitored rock block — which is why the rates exceed the press-reported 20 cm/day for the block. The two D138-flagged polygons’ velocities are D037-track measurements (see the flagged-areas view).',
    placeSlug: 'weisshorn',
    polygonsNote: null,
  },
  {
    id: 'humantay-50',
    place: 'Laguna Humantay, Peru',
    kind: 'EXPLORATORY',
    runLabel: '#50',
    githubRunId: 48550347697,
    windowStart: '2026-08-18',
    windowEnd: '2026-10-20',
    flaggedCount: 2,
    measuredCount: 2,
    status: 'Exploratory screening — 2 flags, mixed ice, weak signal',
    rateRange: '29–31 mm/day',
    marker: { lat: -13.379, lng: -72.585 },
    markerStatus: 'APPROXIMATE',
    markerSource: 'Laguna Humantay; ice face above the lake',
    eventDate: 'Detachments 27 Jul 2026',
    markerNote:
      'Video only, no outline; the event predates the window. Flags are 1–3 km northwest of the lake; C001 is 58.3% on ice, C002 37.2% on ice.',
    placeSlug: 'humantay',
    polygonsNote: null,
  },
  {
    id: 'devastator-creek-51',
    place: 'Devastator Creek, British Columbia',
    kind: 'EXPLORATORY',
    runLabel: '#51',
    githubRunId: 48561489156,
    windowStart: '2026-08-17',
    windowEnd: '2026-10-19',
    flaggedCount: 2,
    measuredCount: 2,
    status: 'Exploratory screening — 2 flags, on Pylon / Capricorn glaciers',
    rateRange: '11–16 mm/day',
    marker: null,
    markerStatus: 'NONE',
    markerSource: '',
    eventDate: 'Event on/before 3 Sep 2026',
    markerNote: 'No marker: the source was cloud-covered and unobserved (BGC).',
    placeSlug: 'devastator-creek',
    polygonsNote: null,
  },
  {
    id: 'sintaphuchhu-52',
    place: 'Sintaphuchhu, Bhutan',
    kind: 'EXPLORATORY',
    runLabel: '#52',
    githubRunId: 48573535765,
    windowStart: '2026-08-14',
    windowEnd: '2026-10-16',
    flaggedCount: 0,
    measuredCount: 0,
    status: 'Exploratory screening — genuine null (0 persistent px after gate)',
    rateRange: null,
    marker: { lat: 28.0635, lng: 89.7146 },
    markerStatus: 'DERIVED',
    markerSource: 'Taktsemakhang confluence (~28.0545 N, 89.7146 E) + ~1 km upstream',
    eventDate: 'Night of 4–5 Nov 2026',
    markerNote:
      'Landslide dammed the stream. No pre-failure movement documented. The marker is derived, not surveyed.',
    placeSlug: null,
    polygonsNote: 'No flagged polygons — nothing to show on the flagged-areas map.',
  },
  {
    id: 'shintaphu-tsho-53',
    place: 'Shintaphu Tsho, Bhutan',
    kind: 'EXPLORATORY',
    runLabel: '#53',
    githubRunId: 48585884940,
    windowStart: '2026-08-14',
    windowEnd: '2026-10-16',
    flaggedCount: 1,
    measuredCount: 1,
    status: 'Exploratory screening — 1 flag, 100% on ice',
    rateRange: '94.18 ± 4.11 mm/day',
    marker: { lat: 28.1686, lng: 89.8529 },
    markerStatus: 'LAKE',
    markerSource: 'Shintaphu Tsho (the lake itself)',
    eventDate: 'GLOF 29 Oct 2026',
    markerNote:
      'Lake only — no collapse marker. The trigger is only “possible”/“likely” ice break-off; no confirmed collapse source exists.',
    placeSlug: 'shintaphu-tsho',
    polygonsNote: null,
  },
];

export function entriesByKind(kind: ArchiveKind): ProcessingArchiveEntry[] {
  return PROCESSING_ARCHIVE.filter((entry) => entry.kind === kind);
}

export function entriesWithMarkers(entries: ProcessingArchiveEntry[]): ProcessingArchiveEntry[] {
  return entries.filter((entry) => entry.marker !== null);
}

export function entriesWithoutMarkers(entries: ProcessingArchiveEntry[]): ProcessingArchiveEntry[] {
  return entries.filter((entry) => entry.marker === null);
}

/**
 * The archive entry for one flagged-areas viewer (?place= slug), or
 * null when no entry links to that viewer. The collapse marker comes
 * only from this entry — never invented on the page.
 */
export function archiveEntryForPlace(placeSlug: string): ProcessingArchiveEntry | null {
  return PROCESSING_ARCHIVE.find((entry) => entry.placeSlug === placeSlug) ?? null;
}

export function markerVisualKind(entry: ProcessingArchiveEntry): MarkerVisualKind {
  if (entry.marker === null) return 'none';
  if (entry.markerStatus === 'CONFIRMED') return 'confirmed';
  if (entry.markerStatus === 'LAKE') return 'lake';
  return 'approximate';
}

export type MarkerStyle = {
  fillColor: string;
  strokeColor: string;
  /** Short label shown next to the marker on the map. */
  label: string;
};

/** Marker colours, one visual group each: confirmed green, approximate amber, lake blue. */
export function collapseMarkerStyle(kind: MarkerVisualKind): MarkerStyle | null {
  if (kind === 'confirmed') {
    return { fillColor: '#15803d', strokeColor: '#14532d', label: 'Confirmed collapse point' };
  }
  if (kind === 'approximate') {
    return { fillColor: '#b45309', strokeColor: '#7c2d12', label: 'Approximate collapse area' };
  }
  if (kind === 'lake') {
    return { fillColor: '#0284c7', strokeColor: '#0c4a6e', label: 'Lake only — no collapse marker' };
  }
  return null;
}

/** Plain-language marker standing shown on the card and in the map popup. */
export function markerStatusLabel(entry: ProcessingArchiveEntry): string {
  if (entry.markerStatus === 'CONFIRMED') return 'Confirmed collapse point';
  if (entry.markerStatus === 'APPROXIMATE') return 'Approximate collapse area';
  if (entry.markerStatus === 'DERIVED') return 'Derived location (approximate)';
  if (entry.markerStatus === 'LAKE') return 'Lake only — no collapse marker';
  return 'No marker';
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/** Popup content for one collapse marker: place, event date, marker standing + source, run link. */
export function collapseMarkerInfoWindowHtml(entry: ProcessingArchiveEntry): string {
  const runUrl = githubRunUrl(entry.githubRunId);
  return (
    '<div style="font:13px/1.5 Arial,sans-serif;color:#142b3b;min-width:220px">' +
    `<b>${escapeHtml(entry.place)}</b> · ${escapeHtml(entry.runLabel)}<br>` +
    `Event: <b>${escapeHtml(entry.eventDate)}</b><br>` +
    `Marker: <b>${escapeHtml(markerStatusLabel(entry))}</b><br>` +
    (entry.markerSource ? `Source: ${escapeHtml(entry.markerSource)}<br>` : '') +
    `<small>${escapeHtml(entry.markerNote)}</small><br>` +
    `<a href="${runUrl}" target="_blank" rel="noreferrer">GitHub Actions run ${entry.githubRunId}</a>` +
    '</div>'
  );
}
