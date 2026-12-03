/**
 * Map-facing helpers for the flagged-areas page: the map options and the
 * per-polygon style. They live here, not in FlaggedAreasPage.tsx, so the
 * page file only exports its component (fast refresh) and so the page
 * tests can pin them without rendering a map.
 */
import type { FlaggedPolygonRecord } from './flaggedAreaMath';

/** Map options for the flagged-areas map. Double-click zoom is off so that
 * rapid taps each register as a click and add a corner while drawing: with
 * it on, the Maps API holds the first tap to see whether a second follows
 * and fires a double-click (and zooms) instead of two clicks, so fast taps
 * lose corners — the first draw attempt in the live check registered only
 * 2 of 4 taps, while slow taps ~700 ms apart registered all 4. */
export function flaggedAreasMapOptions(): google.maps.MapOptions {
  return {
    center: { lat: 28.22, lng: 85.47 },
    zoom: 11,
    mapTypeId: 'terrain',
    mapTypeControl: true,
    fullscreenControl: true,
    streetViewControl: false,
    clickableIcons: false,
    gestureHandling: 'greedy',
    disableDoubleClickZoom: true,
  };
}

/**
 * Outline and fill for one flagged polygon. A selected area must read as
 * selected at a glance, even on a tiny polygon at zoom 11: the border
 * turns dark and thickens (weight 8 against 2 unselected for a measured
 * area), rather than the earlier weight-5 amber-on-amber outline the live
 * check could not clearly see thicken. Invalid areas get the same
 * treatment in grey (weight 7, near-black) so a selected grey area reads
 * as selected too.
 *
 * `referenceDrawing` is true only while the reference area is being
 * drawn. Flagged polygons go quiet then — a tap must add a draw corner,
 * not select anything — because a reference is drawn, never picked from
 * a flagged area. While the TARGET is being drawn the polygons stay
 * clickable, so a tap on one adopts it as the target; while nothing is
 * being drawn a tap selects it for viewing.
 */
export function flaggedPolygonStyle(
  polygon: FlaggedPolygonRecord,
  selected: boolean,
  referenceDrawing: boolean,
): google.maps.PolygonOptions {
  if (polygon.status === 'INVALID_FLAGGED_POLYGON') {
    return {
      strokeColor: selected ? '#1f2937' : '#9aa5ad',
      strokeOpacity: selected ? 1 : 0.85,
      strokeWeight: selected ? 7 : 1.5,
      fillColor: '#9aa5ad',
      fillOpacity: selected ? 0.35 : 0.05,
      clickable: !referenceDrawing,
      zIndex: selected ? 29 : 9,
    };
  }
  return {
    strokeColor: selected ? '#92400e' : '#f59e0b',
    strokeOpacity: selected ? 1 : 0.95,
    strokeWeight: selected ? 8 : 2,
    fillColor: '#f59e0b',
    fillOpacity: selected ? 0.5 : 0.28,
    clickable: !referenceDrawing,
    zIndex: selected ? 30 : 10,
  };
}
