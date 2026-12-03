import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { AreaResultPanel } from './FlaggedAreasPage';
import {
  flaggedAreasMapOptions,
  flaggedPolygonStyle,
} from '../flaggedAreas/flaggedAreaMap';
import {
  verdictForDrawnArea,
  type AreaAggregate,
  type FlaggedPolygonRecord,
} from '../flaggedAreas/flaggedAreaMath';

function emptyAggregate(): AreaAggregate {
  return {
    polygonCount: 0,
    measuredPolygonCount: 0,
    invalidPolygonCount: 0,
    pooled: null,
    counts: { measuredPairs: 0, belowFloorPairs: 0, noRatePairs: 0 },
  };
}

function renderPanel(aggregate: AreaAggregate, closed: boolean): string {
  return renderToStaticMarkup(
    <AreaResultPanel
      title="Area you want to measure"
      intro="Draw the area you want to measure on the map."
      aggregate={aggregate}
      verdict={verdictForDrawnArea(aggregate, null)}
      closed={closed}
    />,
  );
}

describe('empty drawn area', () => {
  it('says plainly when a closed area holds no measured flagged area', () => {
    // The live production check drew a closed target with no measured
    // polygon inside and the panel fell back to the pre-draw prompt, so
    // nothing showed the shape had been registered or was empty.
    const html = renderPanel(emptyAggregate(), true);
    expect(html).toContain('Nothing measured here');
    expect(html).toContain('No measured flagged area falls inside the area you drew');
    expect(html).toContain('Try a larger area, or one that covers a flagged area on the map');
    expect(html).not.toContain('Draw the area you want to measure on the map.');
  });

  it('shows the pre-draw prompt until anything is drawn', () => {
    const html = renderPanel(emptyAggregate(), false);
    expect(html).toContain('Draw the area you want to measure on the map.');
    expect(html).not.toContain('No measured flagged area falls inside the area you drew');
  });

  it('says when a closed area holds only invalid polygons', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 2,
      invalidPolygonCount: 2,
    };
    const html = renderPanel(aggregate, true);
    expect(html).toContain('holds 2 flagged areas, but none of them have a measured velocity');
  });

  it('says when a closed area holds measured polygons but no pair produced a rate', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
    };
    const html = renderPanel(aggregate, true);
    expect(html).toContain('holds 1 measured flagged area, but none of their pairs produced a rate');
  });
});

describe('selected polygon style', () => {
  it('makes a selected measured polygon unmistakable: darker and much thicker', () => {
    // The live check could not clearly see the selected border thicken at
    // the zooms used: weight 5 amber on an amber fill does not read.
    const measured = { status: 'MEASURED' } as FlaggedPolygonRecord;
    const unselected = flaggedPolygonStyle(measured, false, false);
    const selected = flaggedPolygonStyle(measured, true, false);
    expect(unselected.strokeWeight).toBe(2);
    expect(unselected.strokeColor).toBe('#f59e0b');
    expect(selected.strokeWeight).toBe(8);
    expect(selected.strokeColor).toBe('#92400e');
    expect(selected.strokeOpacity).toBe(1);
  });

  it('makes a selected invalid polygon unmistakable too', () => {
    const invalid = { status: 'INVALID_FLAGGED_POLYGON' } as FlaggedPolygonRecord;
    expect(flaggedPolygonStyle(invalid, false, false).strokeWeight).toBe(1.5);
    const selected = flaggedPolygonStyle(invalid, true, false);
    expect(selected.strokeWeight).toBe(7);
    expect(selected.strokeColor).toBe('#1f2937');
  });

  it('makes polygons unclickable while drawing, clickable otherwise', () => {
    const measured = { status: 'MEASURED' } as FlaggedPolygonRecord;
    expect(flaggedPolygonStyle(measured, false, true).clickable).toBe(false);
    expect(flaggedPolygonStyle(measured, false, false).clickable).toBe(true);
    const invalid = { status: 'INVALID_FLAGGED_POLYGON' } as FlaggedPolygonRecord;
    expect(flaggedPolygonStyle(invalid, false, true).clickable).toBe(false);
    expect(flaggedPolygonStyle(invalid, false, false).clickable).toBe(true);
  });
});

describe('draw map options', () => {
  it('switches double-click zoom off so rapid taps each add a corner', () => {
    // With double-click zoom on, the Maps API holds the first tap to see
    // whether a second follows and fires a double-click (and zooms)
    // instead of two clicks, so fast taps lose corners.
    expect(flaggedAreasMapOptions().disableDoubleClickZoom).toBe(true);
    expect(flaggedAreasMapOptions().center).toEqual({ lat: 28.22, lng: 85.47 });
    expect(flaggedAreasMapOptions().zoom).toBe(11);
  });
});
