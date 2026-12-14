import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { AreaResultPanel, CollapseZoneToggle, FlaggedAreasPage, FlaggingRuleToggle } from './FlaggedAreasPage';
import { archiveEntryForPlace } from '../flaggedAreas/processingArchive';
import {
  flaggedAreasMapOptions,
  flaggedPolygonStyle,
} from '../flaggedAreas/flaggedAreaMap';
import {
  FLAGGING_RULES,
  verdictForDrawnArea,
  type AreaAggregate,
  type FlaggedPolygonRecord,
  type RuleCounts,
} from '../flaggedAreas/flaggedAreaMath';

const RULE_COUNTS: Record<'12px' | '10px', RuleCounts> = {
  // Run #23 was flagged under policy v2.0 (12 px minimum): every polygon
  // is at or above 12 pixels, so both rules show the same 46 areas.
  '12px': { total: 46, measured: 46, invalid: 0 },
  '10px': { total: 46, measured: 46, invalid: 0 },
};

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

describe('pasted polygon (WKT)', () => {
  const pastedWkt =
    'POLYGON((85.488 28.228, 85.498 28.228, 85.498 28.238, 85.488 28.238, 85.488 28.228))';

  function renderPastedPanel(aggregate: AreaAggregate, closed: boolean): string {
    return renderToStaticMarkup(
      <AreaResultPanel
        title="Area you want to measure"
        intro="Draw the area you want to measure on the map."
        aggregate={aggregate}
        verdict={verdictForDrawnArea(aggregate, null)}
        closed={closed}
        source="pasted"
        appliedWkt={pastedWkt}
      />,
    );
  }

  it('says "the polygon you pasted" and shows the exact WKT when nothing is measured', () => {
    // A pasted polygon is not drawn, so the panel must not say "the area
    // you drew" — and the researcher must see exactly what was measured.
    const html = renderPastedPanel(emptyAggregate(), true);
    expect(html).toContain('No measured flagged area falls inside the polygon you pasted');
    expect(html).toContain('Try a larger polygon');
    expect(html).toContain('Measuring exactly this polygon:');
    expect(html).toContain(pastedWkt);
    expect(html).not.toContain('the area you drew');
  });

  it('says "the polygon you pasted" when it holds only invalid polygons', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 2,
      invalidPolygonCount: 2,
    };
    const html = renderPastedPanel(aggregate, true);
    expect(html).toContain('The polygon you pasted holds 2 flagged areas');
    expect(html).toContain(pastedWkt);
    expect(html).not.toContain('the area you drew');
  });

  it('shows the exact WKT alongside a measured rate', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: {
        rate_mm_day: 32.97,
        standard_error_mm_day: 1.5,
        ci_95pct_mm_day: [30.03, 35.91],
        pair_count: 4,
      },
      counts: { measuredPairs: 3, belowFloorPairs: 1, noRatePairs: 0 },
    };
    const html = renderPastedPanel(aggregate, true);
    expect(html).toContain('32.97 mm/day');
    expect(html).toContain('Measuring exactly this polygon:');
    expect(html).toContain(pastedWkt);
  });

  it('keeps the drawn wording when no WKT was pasted', () => {
    const html = renderPanel(emptyAggregate(), true);
    expect(html).toContain('No measured flagged area falls inside the area you drew');
    expect(html).not.toContain('Measuring exactly this polygon:');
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

describe('flagging rule toggle', () => {
  function renderToggle(rule: '12px' | '10px'): string {
    return renderToStaticMarkup(
      <FlaggingRuleToggle rule={rule} counts={RULE_COUNTS} onChange={() => {}} />,
    );
  }

  it('offers both rules with their counts from the data', () => {
    const html = renderToggle('12px');
    expect(html).toContain('12 pixels (screening rule, not calibrated) · 46 flagged, 46 measured');
    expect(html).toContain('10 pixels (exploratory) · 46 flagged, 46 measured');
    expect(html).toContain(FLAGGING_RULES['12px'].standingNote);
    expect(html).not.toContain(FLAGGING_RULES['10px'].standingNote);
  });

  it('marks the active rule pressed and shows the other rule’s standing note', () => {
    const html12 = renderToggle('12px');
    expect(html12).toContain('aria-pressed="true"');
    const html10 = renderToggle('10px');
    expect(html10).toContain(FLAGGING_RULES['10px'].standingNote);
    expect(html10).not.toContain(FLAGGING_RULES['12px'].standingNote);
  });

  it('opens the full page on 12 px: 46 flagged, 46 measured, D149 absent, C023 listed', () => {
    // renderToStaticMarkup runs no effects, so no map loads here — the
    // header, toggle, list and panels still render, which is what the
    // default rule pins down.
    const html = renderToStaticMarkup(<FlaggedAreasPage />);
    expect(html).toContain('46 flagged areas, 46 measured');
    expect(html).toContain('12-pixel minimum, not calibrated');
    expect(html).toContain('UNOSAT detachment outline (paper)');
    expect(html).toContain('GOFF_PR_P05023_A098_F016_BW4000_SH-C023');
    expect(html).not.toContain('GOFF_PR_P05023_D149_F074_BW2000_SH-C001');
  });
});

describe('adopted target (click a flagged area while drawing the target)', () => {
  const adoptedId = 'GOFF_PR_P05023_D048_F074_BW2000_SH-C013';

  function renderAdoptedPanel(aggregate: AreaAggregate, closed: boolean): string {
    return renderToStaticMarkup(
      <AreaResultPanel
        title="Area you want to measure"
        intro="Draw the area you want to measure on the map."
        aggregate={aggregate}
        verdict={verdictForDrawnArea(aggregate, null)}
        closed={closed}
        source="adopted"
        adoptedId={adoptedId}
      />,
    );
  }

  it('names the flagged area and shows its pooled rate', () => {
    const aggregate: AreaAggregate = {
      ...emptyAggregate(),
      polygonCount: 1,
      measuredPolygonCount: 1,
      pooled: {
        rate_mm_day: 7.8,
        standard_error_mm_day: 0.11,
        ci_95pct_mm_day: [7.57, 8.03],
        pair_count: 8,
      },
      counts: { measuredPairs: 0, belowFloorPairs: 8, noRatePairs: 4 },
    };
    const html = renderAdoptedPanel(aggregate, true);
    expect(html).toContain('Measuring flagged area');
    expect(html).toContain(adoptedId);
    expect(html).toContain('7.80 mm/day');
    expect(html).toContain('Based on 1 measured flagged area');
    expect(html).not.toContain('Measuring exactly this polygon:');
    expect(html).not.toContain('the area you drew');
  });

  it('says "the flagged area you chose" when nothing is measured', () => {
    const html = renderAdoptedPanel(emptyAggregate(), true);
    expect(html).toContain('No measured flagged area falls inside the flagged area you chose');
    expect(html).toContain('Measuring flagged area');
    expect(html).toContain(adoptedId);
  });

  it('keeps polygons clickable while drawing the target, quiet only while drawing the reference', () => {
    // The click is what adopts the target, so target-draw mode must
    // leave the polygons clickable; reference-draw mode must not, so a
    // tap adds a draw corner instead of selecting anything.
    const measured = { status: 'MEASURED' } as FlaggedPolygonRecord;
    expect(flaggedPolygonStyle(measured, false, false).clickable).toBe(true);
    expect(flaggedPolygonStyle(measured, false, true).clickable).toBe(false);
  });

  it('tells the visitor on the page that a flagged area can be clicked as the target', () => {
    const html = renderToStaticMarkup(<FlaggedAreasPage />);
    expect(html).toContain('click any flagged area on the map to measure it');
    expect(html).toContain('flagged areas cannot be chosen as the reference');
  });
});

describe('candidate-list order label', () => {
  it('states next to the list that the order is size order, not a priority order', () => {
    // Roadmap ranking workstream: until a ranking is validated, the only
    // honest change is to label the order that exists. The note is rendered
    // from the delivered data file, so the page cannot drift from the data.
    const html = renderToStaticMarkup(<FlaggedAreasPage />);
    expect(html).toContain('Or choose a flagged area from the list:');
    expect(html).toContain(
      'Candidates are listed in Stage 1 component-size order within each series block (largest first; D048 block, then A098 block). This order is NOT a priority order. Velocities are shown per candidate but play no part in the order.',
    );
  });

  it('adds no sort control, Top-N view, or priority badge', () => {
    // "priority" itself appears in the required label ("NOT a priority
    // order"), so the negative assertions target the forbidden UI: a sort
    // control, a Top-N view, or a priority score/badge.
    const html = renderToStaticMarkup(<FlaggedAreasPage />);
    expect(html).not.toMatch(/sort by/i);
    expect(html).not.toMatch(/top ?\d/i);
    expect(html).not.toMatch(/priority (score|badge|ranking)/i);
    expect(html).not.toContain('priority_score');
  });
});

describe('collapse zone toggle', () => {
  it('renders "Show collapse zone" checked when the place has a marker', () => {
    // The marker comes from the processing archive entry for the place —
    // the Langtang entry's marker is the Meena detachment point.
    const entry = archiveEntryForPlace('langtang')!;
    const html = renderToStaticMarkup(
      <CollapseZoneToggle entry={entry} checked={true} onChange={() => {}} />,
    );
    expect(html).toContain('Show collapse zone');
    expect(html).toContain('checked');
    expect(html).toContain('Confirmed collapse point');
    expect(html).toContain('26 Aug 2026, 02:52:10 UTC');
    expect(html).not.toContain('disabled');
  });

  it('renders disabled with the no-marker reason when the place has no marker', () => {
    // Devastator Creek has a viewer but no collapse marker: the source
    // was cloud-covered and unobserved.
    const entry = archiveEntryForPlace('devastator-creek')!;
    const html = renderToStaticMarkup(
      <CollapseZoneToggle entry={entry} checked={false} onChange={() => {}} />,
    );
    expect(html).toContain('Show collapse zone');
    expect(html).toContain('disabled');
    expect(html).toContain('No collapse marker for this place');
    expect(html).toContain('cloud-covered and unobserved');
  });

  it('renders unchecked when the place has no marker even if checked is passed', () => {
    // The page defaults showCollapseZone to true, so a no-marker place
    // must still render unchecked — a disabled checked box would imply
    // a zone is shown when none is.
    const entry = archiveEntryForPlace('devastator-creek')!;
    const html = renderToStaticMarkup(
      <CollapseZoneToggle entry={entry} checked={true} onChange={() => {}} />,
    );
    expect(html).toContain('Show collapse zone');
    expect(html).toContain('disabled');
    expect(html).not.toContain('checked');
    expect(html).toContain('No collapse marker for this place');
  });

  it('opens the full page on Langtang with the toggle on and the collapse legend', () => {
    // renderToStaticMarkup runs no effects, so no map loads here — the
    // toggle and the legend entry still render, which is what the
    // default (checked) state pins down.
    const html = renderToStaticMarkup(<FlaggedAreasPage />);
    expect(html).toContain('Show collapse zone');
    expect(html).toContain('checked');
    expect(html).toContain('Confirmed collapse point');
    expect(html).toContain('Collapse zone, Confirmed collapse point');
  });
});
