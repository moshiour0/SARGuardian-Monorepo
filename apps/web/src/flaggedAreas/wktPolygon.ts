/**
 * Strict WKT polygon parsing for the flagged-areas page.
 *
 * A researcher can paste an exact polygon instead of drawing one by hand:
 * POLYGON((longitude latitude, longitude latitude, ...)). The parser is
 * strict on purpose — hand-drawing is approximate, but a pasted polygon
 * claims to be exact, so anything that does not parse cleanly is rejected
 * with a named error and nothing is applied. Bad input is never silently
 * accepted, guessed at, or "fixed".
 *
 * Rules, in the order they are checked:
 *   - the text must start with POLYGON and hold one outer ring only
 *     (POLYGON((...))); anything else, including MULTIPOLYGON and a
 *     polygon with holes, is rejected;
 *   - every corner is exactly two numbers, longitude then latitude;
 *   - longitude in [-180, 180], latitude in [-90, 90];
 *   - at least 4 positions (3 corners plus the closing point);
 *   - the ring must be closed: the last point repeats the first.
 *
 * The returned ring drops the closing duplicate, matching how the page
 * stores a drawn ring (an open list of corners). formatWktPolygon puts
 * the closing point back, so the page can show the researcher exactly
 * what is being measured.
 */
import type { LonLat } from './flaggedAreaMath';

export type WktPolygonResult =
  | { ok: true; ring: LonLat[] }
  | { ok: false; error: string };

const NUMBER_PATTERN = /^-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/;

const KNOWN_GEOMETRY_KEYWORDS = [
  'POINT',
  'LINESTRING',
  'POLYGON',
  'MULTIPOINT',
  'MULTILINESTRING',
  'MULTIPOLYGON',
  'GEOMETRYCOLLECTION',
];

function fail(error: string): WktPolygonResult {
  return { ok: false, error };
}

export function parseWktPolygon(input: string): WktPolygonResult {
  const text = input.trim();
  if (!text) {
    return fail(
      'Paste a polygon in WKT format first — for example POLYGON((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.28, 85.54 28.27)).',
    );
  }
  const keywordMatch = /^([A-Za-z]+)\s*\(/.exec(text);
  if (!keywordMatch) {
    return fail('The text must start with POLYGON((...)) — no geometry keyword was found.');
  }
  const keyword = (keywordMatch[1] ?? '').toUpperCase();
  if (keyword !== 'POLYGON') {
    if (KNOWN_GEOMETRY_KEYWORDS.includes(keyword)) {
      return fail(`Only a single POLYGON is accepted — this looks like a ${keyword}.`);
    }
    return fail(`The text must start with POLYGON((...)) — "${keyword}" is not a polygon.`);
  }
  const openMatch = /^POLYGON\s*\(\s*\(/i.exec(text);
  if (!openMatch) {
    return fail('Expected POLYGON((...)) — the double opening brackets are missing.');
  }
  const body = text.slice(openMatch[0].length);
  if (!body.endsWith('))')) {
    if (body.includes('))')) {
      return fail('Unexpected text after the closing brackets — nothing may follow the final )).');
    }
    return fail('The polygon is not closed — it must end with )).');
  }
  const inner = body.slice(0, -2);
  if (inner.includes('(') || inner.includes(')')) {
    return fail(
      'Unexpected brackets inside the ring — a polygon takes one outer ring only, no holes and no extra brackets.',
    );
  }
  const rawPositions = inner.split(',');
  const positions: LonLat[] = [];
  for (const rawPosition of rawPositions) {
    const position = rawPosition.trim();
    if (!position) {
      return fail('An empty corner was found — check for a stray comma.');
    }
    const tokens = position.split(/\s+/);
    if (tokens.length !== 2) {
      return fail(
        `Each corner must be exactly two numbers, longitude then latitude — "${position}" has ${tokens.length}.`,
      );
    }
    const [lonText = '', latText = ''] = tokens;
    if (!NUMBER_PATTERN.test(lonText) || !NUMBER_PATTERN.test(latText)) {
      return fail(`"${position}" is not two numbers — each corner must be longitude then latitude.`);
    }
    const lon = Number(lonText);
    const lat = Number(latText);
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) {
      return fail(`"${position}" is not two finite numbers.`);
    }
    if (lon < -180 || lon > 180) {
      return fail(`Longitude ${lon} is outside -180 to 180.`);
    }
    if (lat < -90 || lat > 90) {
      return fail(`Latitude ${lat} is outside -90 to 90.`);
    }
    positions.push([lon, lat]);
  }
  if (positions.length < 4) {
    return fail(
      `A polygon needs at least 3 corners plus the closing point — this has ${positions.length} position${positions.length === 1 ? '' : 's'}.`,
    );
  }
  const first = positions[0];
  const last = positions[positions.length - 1];
  if (!first || !last || first[0] !== last[0] || first[1] !== last[1]) {
    return fail('The ring is not closed — the first and last points must match (the last point must repeat the first).');
  }
  // Drop the closing duplicate: the page stores a ring as its corners.
  return { ok: true, ring: positions.slice(0, -1) };
}

/**
 * Canonical WKT for a stored ring: POLYGON((lon lat, ...)) with the
 * closing point repeated. This is what the page shows back, so the
 * researcher sees exactly the polygon being measured.
 */
export function formatWktPolygon(ring: LonLat[]): string {
  if (ring.length === 0) return 'POLYGON(())';
  const first = ring[0] ?? [0, 0];
  const corners = [...ring, first].map(([lon, lat]) => `${lon} ${lat}`);
  return `POLYGON((${corners.join(', ')}))`;
}
