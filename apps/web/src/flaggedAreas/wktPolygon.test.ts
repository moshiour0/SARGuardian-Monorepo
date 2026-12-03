import { describe, expect, it } from 'vitest';
import { formatWktPolygon, parseWktPolygon } from './wktPolygon';

const VALID = 'POLYGON((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.28, 85.54 28.27))';

describe('parseWktPolygon', () => {
  it('accepts a valid closed polygon and drops the closing duplicate', () => {
    const result = parseWktPolygon(VALID);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toEqual([
      [85.54, 28.27],
      [85.55, 28.27],
      [85.55, 28.28],
      [85.54, 28.28],
    ]);
  });

  it('accepts extra whitespace, newlines and a lowercase keyword', () => {
    const result = parseWktPolygon(
      '  polygon  ((  85.54   28.27 ,\n 85.55 28.27, 85.55 28.28, 85.54 28.28, 85.54 28.27  ))  ',
    );
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring).toHaveLength(4);
  });

  it('accepts negative and scientific-notation numbers', () => {
    const result = parseWktPolygon(
      'POLYGON((-1.5e2 28.27, -149.9 28.27, -149.9 28.28, -1.5e2 28.28, -1.5e2 28.27))',
    );
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.ring[0]).toEqual([-150, 28.27]);
  });

  it('rejects an unclosed ring and names the problem', () => {
    const result = parseWktPolygon('POLYGON((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.28))');
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('not closed');
    expect(result.error).toContain('first and last points must match');
  });

  it('rejects too few positions', () => {
    const result = parseWktPolygon('POLYGON((85.54 28.27, 85.55 28.27, 85.54 28.27))');
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('at least 3 corners');
  });

  it('rejects a longitude outside -180 to 180', () => {
    const result = parseWktPolygon(
      'POLYGON((200 28.27, 85.55 28.27, 85.55 28.28, 200 28.27))',
    );
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('Longitude 200 is outside -180 to 180');
  });

  it('rejects a latitude outside -90 to 90', () => {
    const result = parseWktPolygon(
      'POLYGON((85.54 100, 85.55 28.27, 85.55 28.28, 85.54 100))',
    );
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('Latitude 100 is outside -90 to 90');
  });

  it('rejects a non-numeric corner', () => {
    const result = parseWktPolygon(
      'POLYGON((85.54 north, 85.55 28.27, 85.55 28.28, 85.54 north))',
    );
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('is not two numbers');
  });

  it('rejects a corner with the wrong number of values', () => {
    const result = parseWktPolygon(
      'POLYGON((85.54 28.27 0, 85.55 28.27, 85.55 28.28, 85.54 28.27 0))',
    );
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('exactly two numbers');
  });

  it('rejects a MULTIPOLYGON and names it', () => {
    const result = parseWktPolygon(
      'MULTIPOLYGON(((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.27)))',
    );
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('Only a single POLYGON is accepted');
    expect(result.error).toContain('MULTIPOLYGON');
  });

  it('rejects a polygon with holes', () => {
    const result = parseWktPolygon(
      'POLYGON((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.28, 85.54 28.27), (85.545 28.275, 85.546 28.275, 85.546 28.276, 85.545 28.275))',
    );
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('one outer ring only');
  });

  it('rejects text after the closing brackets', () => {
    const result = parseWktPolygon(`${VALID} and some more text`);
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('nothing may follow the final ))');
  });

  it('rejects a missing closing bracket', () => {
    const result = parseWktPolygon('POLYGON((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.27)');
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('must end with ))');
  });

  it('rejects an empty input', () => {
    const result = parseWktPolygon('   ');
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('Paste a polygon in WKT format first');
  });

  it('rejects a stray comma', () => {
    const result = parseWktPolygon('POLYGON((85.54 28.27,, 85.55 28.27, 85.55 28.28, 85.54 28.27))');
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error).toContain('stray comma');
  });
});

describe('formatWktPolygon', () => {
  it('writes the closing point back and round-trips through the parser', () => {
    const first = parseWktPolygon(VALID);
    expect(first.ok).toBe(true);
    if (!first.ok) return;
    const formatted = formatWktPolygon(first.ring);
    expect(formatted).toBe(VALID);
    const second = parseWktPolygon(formatted);
    expect(second).toEqual(first);
  });
});
