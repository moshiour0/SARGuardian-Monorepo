import { useEffect, useMemo, useRef, useState } from 'react';
import { importLibrary } from '@googlemaps/js-api-loader';
import { configureGoogleMaps } from '../googleMapsLoader';
import rawData from '../data/langtangRun46733755242FlaggedAreas.json';
import {
  aggregateDrawnArea,
  countsLine,
  formatCmYear,
  formatRate,
  formatWindow,
  homeSeriesPooled,
  isImplausibleRate,
  relativeMovement,
  verdictForDrawnArea,
  type AreaAggregate,
  type AreaVerdict,
  type FlaggedAreasFile,
  type LonLat,
} from '../flaggedAreas/flaggedAreaMath';
import { flaggedAreasMapOptions, flaggedPolygonStyle } from '../flaggedAreas/flaggedAreaMap';
import './FlaggedAreasPage.css';

const data = rawData as unknown as FlaggedAreasFile;
const RUN_URL = 'https://github.com/moshiour0/SARGuardian-Monorepo/actions/runs/46733755242';

type DrawRole = 'target' | 'reference';

const ROLE_STYLE: Record<DrawRole, { strokeColor: string; fillColor: string }> = {
  target: { strokeColor: '#f7c66b', fillColor: '#f7c66b' },
  reference: { strokeColor: '#38bdf8', fillColor: '#38bdf8' },
};

function parseAoiWkt(wkt: string): LonLat[] {
  const match = /POLYGON\s*\(\s*\(\s*(.*?)\s*\)\s*\)/i.exec(wkt);
  if (!match) return [];
  return match[1]
    .split(',')
    .map((pair) => {
      const [lon, lat] = pair.trim().split(/\s+/);
      return [Number(lon), Number(lat)] as LonLat;
    })
    .filter(([lon, lat]) => Number.isFinite(lon) && Number.isFinite(lat));
}

function formatPairDate(value: string): string {
  const match = /^(\d{4})(\d{2})(\d{2})$/.exec(value);
  if (!match) return value;
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return `${Number(match[3])} ${months[Number(match[2]) - 1] ?? ''} ${match[1]}`;
}

function seriesLabel(seriesKey: string[]): string {
  const [, track, direction, frame, bandwidth, , crid] = seriesKey;
  return `${direction}${track} · F${frame} · BW${bandwidth} · ${crid}`;
}

function sameRing(first: LonLat[], second: LonLat[]): boolean {
  return first.length === second.length
    && first.every(([lng, lat], index) => lng === second[index]?.[0] && lat === second[index]?.[1]);
}

function VerdictBadge({ verdict }: { verdict: AreaVerdict }) {
  return <p className={`flagged-verdict is-${verdict.kind}`} role="status">{verdict.headline}</p>;
}

export function AreaResultPanel({
  title,
  intro,
  aggregate,
  verdict,
  closed,
}: {
  title: string;
  intro: string;
  aggregate: AreaAggregate;
  verdict: AreaVerdict;
  /** True once the area has been drawn and closed. A closed area that
   * holds nothing must say so, not fall back to the pre-draw prompt. */
  closed: boolean;
}) {
  const pooled = aggregate.pooled;
  if (!pooled && aggregate.polygonCount === 0) {
    if (closed) {
      return (
        <section className="flagged-panel" aria-label={title}>
          <h2>{title}</h2>
          <VerdictBadge verdict={verdict} />
          <p>
            No measured flagged area falls inside the area you drew, so there is nothing to measure here. Try a
            larger area, or one that covers a flagged area on the map.
          </p>
        </section>
      );
    }
    return (
      <section className="flagged-panel" aria-label={title}>
        <h2>{title}</h2>
        <p>{intro}</p>
      </section>
    );
  }
  if (!pooled) {
    if (aggregate.measuredPolygonCount === 0) {
      return (
        <section className="flagged-panel" aria-label={title}>
          <h2>{title}</h2>
          <VerdictBadge verdict={verdict} />
          <p>
            The area you drew holds {aggregate.invalidPolygonCount} flagged area
            {aggregate.invalidPolygonCount === 1 ? '' : 's'}, but none of {aggregate.invalidPolygonCount === 1 ? 'it has' : 'them have'} a
            measured velocity, so there is nothing to show. That is not the same as zero movement — it means nothing was
            measured here.
          </p>
        </section>
      );
    }
    return (
      <section className="flagged-panel" aria-label={title}>
        <h2>{title}</h2>
        <VerdictBadge verdict={verdict} />
        <p>
          The area you drew holds {aggregate.measuredPolygonCount} measured flagged area
          {aggregate.measuredPolygonCount === 1 ? '' : 's'}, but none of their pairs produced a rate, so there is
          nothing to show. That is not the same as zero movement — it means nothing was measured here.
        </p>
      </section>
    );
  }
  return (
    <section className="flagged-panel" aria-label={title}>
      <h2>{title}</h2>
      <VerdictBadge verdict={verdict} />
      <p className="flagged-big-rate">
        <strong>{formatRate(pooled.rate_mm_day)} mm/day</strong>
        <span> ({formatCmYear(pooled.rate_mm_day)} cm/year)</span>
      </p>
      <p>
        95% interval: {formatRate(pooled.ci_95pct_mm_day[0])} to {formatRate(pooled.ci_95pct_mm_day[1])} mm/day —
        a window-average rate over the pairs used, not an instant speed.
      </p>
      <p className="flagged-counts">{countsLine(aggregate)}</p>
      <p>{verdict.explanation}</p>
    </section>
  );
}

export function FlaggedAreasPage() {
  const mapElementRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<google.maps.Map | null>(null);
  const aoiOverlayRef = useRef<google.maps.Polygon | null>(null);
  const flaggedOverlaysRef = useRef(new Map<string, google.maps.Polygon[]>());
  const flaggedListenersRef = useRef<google.maps.MapsEventListener[]>([]);
  // Invisible, wide-stroke copies of the flagged polygons, one per ring.
  // The polygons are tiny (about 0.07 km², a few pixels at zoom 11) and
  // fragmented, so a click on the visible outline easily misses; the hit
  // copy widens the clickable target by ~5 px on each side of every edge
  // while staying below the visible overlays, so clicks on the polygon
  // itself still land on the visible outline. Same click, same selection.
  const flaggedHitOverlaysRef = useRef(new Map<string, google.maps.Polygon[]>());
  const flaggedHitListenersRef = useRef<google.maps.MapsEventListener[]>([]);
  const drawnOverlaysRef = useRef<Record<DrawRole, google.maps.Polygon | null>>({
    target: null,
    reference: null,
  });
  const drawnListenersRef = useRef<Record<DrawRole, google.maps.MapsEventListener[]>>({
    target: [],
    reference: [],
  });

  const [map, setMap] = useState<google.maps.Map | null>(null);
  const [mapError, setMapError] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [drawingRole, setDrawingRole] = useState<DrawRole | null>(null);
  const [targetRing, setTargetRing] = useState<LonLat[]>([]);
  const [targetClosed, setTargetClosed] = useState(false);
  const [referenceRing, setReferenceRing] = useState<LonLat[]>([]);
  const [referenceClosed, setReferenceClosed] = useState(false);
  const [drawNote, setDrawNote] = useState('');

  const drawingRoleRef = useRef<DrawRole | null>(null);
  drawingRoleRef.current = drawingRole;
  const targetRingRef = useRef(targetRing);
  targetRingRef.current = targetRing;
  const referenceRingRef = useRef(referenceRing);
  referenceRingRef.current = referenceRing;

  const aoiRing = useMemo(() => parseAoiWkt(data.aoi_wkt), []);
  const selected = useMemo(
    () => data.polygons.find((polygon) => polygon.candidate_id === selectedId) ?? null,
    [selectedId],
  );
  const targetAggregate = useMemo(
    () => aggregateDrawnArea(data.polygons, targetClosed ? targetRing : null),
    [targetRing, targetClosed],
  );
  const referenceAggregate = useMemo(
    () => aggregateDrawnArea(data.polygons, referenceClosed ? referenceRing : null),
    [referenceRing, referenceClosed],
  );
  const targetVerdict = useMemo(
    () => verdictForDrawnArea(targetAggregate, referenceClosed ? referenceAggregate : null),
    [targetAggregate, referenceAggregate, referenceClosed],
  );
  const referenceVerdict = useMemo(
    () => verdictForDrawnArea(referenceAggregate, null),
    [referenceAggregate],
  );
  const relative = useMemo(
    () => relativeMovement(targetAggregate.pooled, referenceAggregate.pooled),
    [targetAggregate, referenceAggregate],
  );
  const selectedHomePooled = selected ? homeSeriesPooled(selected) : null;
  const provenance = data.provenance;

  useEffect(() => {
    let active = true;
    const apiKey = (import.meta.env.VITE_GOOGLE_MAPS_API_KEY as string | undefined)?.trim();
    if (!apiKey) {
      setMapError('Google Maps is not configured in this build, so the map cannot load. You can still choose a flagged area from the list below; drawing needs the map.');
      return () => {
        active = false;
      };
    }
    try {
      configureGoogleMaps(apiKey);
    } catch {
      setMapError('Google Maps was already initialised with a different API key, so the map cannot load here.');
      return () => {
        active = false;
      };
    }
    if (!mapElementRef.current) {
      return () => {
        active = false;
      };
    }
    void importLibrary('maps')
      .then((library) => {
        if (!active || !mapElementRef.current) return;
        const maps = library as google.maps.MapsLibrary;
        const instance = new maps.Map(mapElementRef.current, flaggedAreasMapOptions());
        mapRef.current = instance;
        setMap(instance);
        setMapError('');
      })
      .catch(() => {
        if (active) {
          setMapError('Google Maps could not load. Check the API-key restrictions and allowed website referrers, then reload.');
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!map) return undefined;
    const aoi = new google.maps.Polygon({
      paths: aoiRing.map(([lng, lat]) => ({ lng, lat })),
      strokeColor: '#f8fbff',
      strokeOpacity: 0.9,
      strokeWeight: 2,
      fillColor: '#ffffff',
      fillOpacity: 0.02,
      clickable: false,
      zIndex: 1,
    });
    aoi.setMap(map);
    aoiOverlayRef.current = aoi;
    const overlays = new Map<string, google.maps.Polygon[]>();
    const listeners: google.maps.MapsEventListener[] = [];
    const hitOverlays = new Map<string, google.maps.Polygon[]>();
    const hitListeners: google.maps.MapsEventListener[] = [];
    for (const polygon of data.polygons) {
      const created: google.maps.Polygon[] = [];
      const hitCreated: google.maps.Polygon[] = [];
      for (const ring of polygon.geometry.coordinates) {
        const overlay = new google.maps.Polygon({
          paths: ring.map(([lng, lat]) => ({ lng, lat })),
          ...flaggedPolygonStyle(polygon, false, false),
          map,
        });
        listeners.push(overlay.addListener('click', () => setSelectedId(polygon.candidate_id)));
        created.push(overlay);
        const hit = new google.maps.Polygon({
          paths: ring.map(([lng, lat]) => ({ lng, lat })),
          strokeColor: '#000000',
          strokeOpacity: 0,
          strokeWeight: 10,
          fillColor: '#000000',
          fillOpacity: 0,
          clickable: true,
          zIndex: 5,
          map,
        });
        hitListeners.push(hit.addListener('click', () => setSelectedId(polygon.candidate_id)));
        hitCreated.push(hit);
      }
      overlays.set(polygon.candidate_id, created);
      hitOverlays.set(polygon.candidate_id, hitCreated);
    }
    flaggedOverlaysRef.current = overlays;
    flaggedListenersRef.current = listeners;
    flaggedHitOverlaysRef.current = hitOverlays;
    flaggedHitListenersRef.current = hitListeners;
    const bounds = new google.maps.LatLngBounds();
    aoiRing.forEach(([lng, lat]) => bounds.extend({ lng, lat }));
    if (!bounds.isEmpty()) map.fitBounds(bounds, 48);
    return () => {
      listeners.forEach((listener) => listener.remove());
      overlays.forEach((list) => list.forEach((overlay) => overlay.setMap(null)));
      hitListeners.forEach((listener) => listener.remove());
      hitOverlays.forEach((list) => list.forEach((overlay) => overlay.setMap(null)));
      aoi.setMap(null);
      aoiOverlayRef.current = null;
    };
  }, [map, aoiRing]);

  useEffect(() => {
    for (const polygon of data.polygons) {
      const overlays = flaggedOverlaysRef.current.get(polygon.candidate_id) ?? [];
      for (const overlay of overlays) {
        overlay.setOptions(
          flaggedPolygonStyle(polygon, polygon.candidate_id === selectedId, drawingRole !== null),
        );
      }
    }
    // The hit copies must go quiet while drawing, like the visible
    // outlines: a draw tap near a polygon must add a corner, not select it.
    const clickable = drawingRole === null;
    for (const list of flaggedHitOverlaysRef.current.values()) {
      for (const overlay of list) {
        overlay.setOptions({ clickable });
      }
    }
  }, [selectedId, drawingRole]);

  useEffect(() => {
    if (!map) return undefined;
    const listener = map.addListener('click', (event: google.maps.MapMouseEvent) => {
      const role = drawingRoleRef.current;
      if (!role || !event.latLng) return;
      const point: LonLat = [
        Number(event.latLng.lng().toFixed(7)),
        Number(event.latLng.lat().toFixed(7)),
      ];
      const current = role === 'target' ? targetRingRef.current : referenceRingRef.current;
      if (current.length >= 500) {
        setDrawNote('A drawn area is limited to 500 corners.');
        return;
      }
      if (current.some(([lng, lat]) => lng === point[0] && lat === point[1])) {
        setDrawNote('That corner already exists in this area.');
        return;
      }
      setDrawNote('');
      if (role === 'target') {
        setTargetRing((points) => [...points, point]);
        setTargetClosed(false);
      } else {
        setReferenceRing((points) => [...points, point]);
        setReferenceClosed(false);
      }
    });
    return () => listener.remove();
  }, [map]);

  useEffect(() => {
    if (!map) return undefined;
    const syncDrawn = (role: DrawRole, ring: LonLat[], closed: boolean) => {
      const style = ROLE_STYLE[role];
      const editable = closed && drawingRole === null;
      let overlay = drawnOverlaysRef.current[role];
      const listeners = drawnListenersRef.current[role];
      if (ring.length === 0) {
        listeners.forEach((listener) => listener.remove());
        drawnListenersRef.current[role] = [];
        overlay?.setMap(null);
        drawnOverlaysRef.current[role] = null;
        return;
      }
      const path = ring.map(([lng, lat]) => ({ lng, lat }));
      if (!overlay) {
        overlay = new google.maps.Polygon({
          paths: path,
          strokeColor: style.strokeColor,
          strokeOpacity: 1,
          strokeWeight: 3,
          fillColor: style.fillColor,
          fillOpacity: closed ? 0.18 : 0.06,
          editable,
          draggable: false,
          clickable: true,
          zIndex: role === 'target' ? 40 : 39,
        });
        overlay.setMap(map);
        drawnOverlaysRef.current[role] = overlay;
      } else {
        overlay.setOptions({ editable, fillOpacity: closed ? 0.18 : 0.06 });
        const current = overlay
          .getPath()
          .getArray()
          .map((point) => [Number(point.lng().toFixed(7)), Number(point.lat().toFixed(7))] as LonLat);
        if (!sameRing(current, ring)) {
          listeners.forEach((listener) => listener.remove());
          drawnListenersRef.current[role] = [];
          overlay.setPath(path);
        }
      }
      if (editable) {
        const readPath = () => {
          const next = overlay
            ?.getPath()
            .getArray()
            .map((point) => [Number(point.lng().toFixed(7)), Number(point.lat().toFixed(7))] as LonLat) ?? [];
          if (next.length >= 3) {
            if (role === 'target') setTargetRing(next);
            else setReferenceRing(next);
          }
        };
        const pathObject = overlay.getPath();
        drawnListenersRef.current[role] = [
          pathObject.addListener('set_at', readPath),
          pathObject.addListener('insert_at', readPath),
          pathObject.addListener('remove_at', readPath),
        ];
      } else {
        listeners.forEach((listener) => listener.remove());
        drawnListenersRef.current[role] = [];
      }
    };
    syncDrawn('target', targetRing, targetClosed);
    syncDrawn('reference', referenceRing, referenceClosed);
    return () => {
      Object.values(drawnListenersRef.current)
        .flat()
        .forEach((listener) => listener.remove());
      drawnListenersRef.current = { target: [], reference: [] };
    };
  }, [map, targetRing, targetClosed, referenceRing, referenceClosed, drawingRole]);

  useEffect(
    () => () => {
      Object.values(drawnListenersRef.current)
        .flat()
        .forEach((listener) => listener.remove());
      Object.values(drawnOverlaysRef.current).forEach((overlay) => overlay?.setMap(null));
      flaggedListenersRef.current.forEach((listener) => listener.remove());
      flaggedOverlaysRef.current.forEach((list) => list.forEach((overlay) => overlay.setMap(null)));
      flaggedHitListenersRef.current.forEach((listener) => listener.remove());
      flaggedHitOverlaysRef.current.forEach((list) => list.forEach((overlay) => overlay.setMap(null)));
      aoiOverlayRef.current?.setMap(null);
    },
    [],
  );

  const startDrawing = (role: DrawRole) => {
    if (role === 'target') {
      setTargetRing([]);
      setTargetClosed(false);
    } else {
      setReferenceRing([]);
      setReferenceClosed(false);
    }
    setDrawNote('');
    setDrawingRole(role);
  };

  const closeDrawing = () => {
    if (!drawingRole) return;
    const ring = drawingRole === 'target' ? targetRing : referenceRing;
    if (ring.length < 3) return;
    if (drawingRole === 'target') setTargetClosed(true);
    else setReferenceClosed(true);
    setDrawingRole(null);
  };

  const undoVertex = () => {
    if (!drawingRole) return;
    if (drawingRole === 'target') {
      setTargetRing((points) => points.slice(0, -1));
      setTargetClosed(false);
    } else {
      setReferenceRing((points) => points.slice(0, -1));
      setReferenceClosed(false);
    }
  };

  const clearDrawn = (role: DrawRole) => {
    if (role === 'target') {
      setTargetRing([]);
      setTargetClosed(false);
    } else {
      setReferenceRing([]);
      setReferenceClosed(false);
    }
    if (drawingRole === role) setDrawingRole(null);
  };

  const drawingVertices = drawingRole === 'target' ? targetRing.length : referenceRing.length;
  const selectedHomeSeries = selected?.goff_series.find((series) => series.home_series) ?? null;

  return (
    <div className="flagged-areas-page">
      <div className="flagged-areas-inner">
        <header className="flagged-header">
          <p className="section-eyebrow">SARGUARDIAN · LANGTANG, GOSAIKUNDA-04</p>
          <h1>Flagged areas — what moved, and how fast</h1>
          <p>
            Run #16 · {formatWindow(provenance.window.start_date, provenance.window.end_date)} · science{' '}
            {provenance.science_revision_short} · flagging policy v1.0 · 60 flagged areas, 45 measured, 15 without a
            velocity.
          </p>
        </header>

        <div className="flagged-honesty" role="note">
          <strong>Read this first — exploratory result, not a confirmed finding.</strong> The flagging thresholds are
          not calibrated. These 60 areas are review candidates, not confirmed displacement, and movement is not
          confirmed for this run. GUNW velocity is withheld for every area. The detachment area is not covered — the
          nearest flagged edge is 1.26 km away.
        </div>

        <div className="flagged-map-shell">
          <div className="flagged-draw-toolbar" role="group" aria-label="Draw areas to measure">
            <button
              type="button"
              className={drawingRole === 'target' ? 'is-active' : ''}
              onClick={() => startDrawing('target')}
            >
              Draw the area you want to measure
            </button>
            <button
              type="button"
              className={drawingRole === 'reference' ? 'is-active' : ''}
              onClick={() => startDrawing('reference')}
            >
              Draw a stable area to compare it with
            </button>
            {drawingRole && (
              <>
                <span className="flagged-draw-hint">
                  Drawing {drawingRole === 'target' ? 'the target area' : 'the reference area'}. Tap the map to add
                  corners ({drawingVertices} so far), then close the area.
                </span>
                <button type="button" onClick={closeDrawing} disabled={drawingVertices < 3}>
                  Close area
                </button>
                <button type="button" onClick={undoVertex} disabled={drawingVertices === 0}>
                  Undo corner
                </button>
                <button type="button" onClick={() => clearDrawn(drawingRole)}>
                  Clear
                </button>
              </>
            )}
          </div>
          <div
            className="flagged-map"
            ref={mapElementRef}
            role="application"
            aria-label="Map of flagged areas from run 16, Langtang"
          />
          {mapError && (
            <div className="flagged-map-message is-error" role="alert">
              {mapError}
            </div>
          )}
          {drawNote && (
            <div className="flagged-map-message" role="status">
              {drawNote}
            </div>
          )}
          <div className="flagged-legend" aria-label="Map legend">
            <span>
              <i className="is-measured" /> Measured flagged area — click it
            </span>
            <span>
              <i className="is-invalid" /> Flagged area with no velocity
            </span>
            <span>
              <i className="is-aoi" /> Job area
            </span>
            <span>
              <i className="is-target" /> Area you want to measure
            </span>
            <span>
              <i className="is-reference" /> Stable area to compare with
            </span>
          </div>
        </div>

        <div className="flagged-select-row">
          <label htmlFor="flagged-area-select">Or choose a flagged area from the list:</label>
          <select
            id="flagged-area-select"
            value={selectedId ?? ''}
            onChange={(event) => setSelectedId(event.target.value || null)}
          >
            <option value="">— No area selected —</option>
            {data.polygons.map((polygon) => {
              const home = homeSeriesPooled(polygon);
              return (
                <option key={polygon.candidate_id} value={polygon.candidate_id}>
                  {polygon.candidate_id}
                  {home ? ` — ${formatRate(home.rate_mm_day)} mm/day` : ' — no velocity'}
                </option>
              );
            })}
          </select>
          {selectedId && (
            <button type="button" onClick={() => setSelectedId(null)}>
              Clear selection
            </button>
          )}
        </div>

        <div className="flagged-panels">
          <section className="flagged-panel" aria-label="Selected flagged area">
            <h2>Selected flagged area</h2>
            {!selected && (
              <p>
                Click a flagged area on the map — its border turns dark and thickens so it reads as selected — or
                choose one from the list above.
              </p>
            )}
            {selected && selected.status === 'INVALID_FLAGGED_POLYGON' && (
              <>
                <p className="flagged-verdict is-no-measurement" role="status">
                  This flagged area has no velocity
                </p>
                <p>
                  <strong>{selected.candidate_id}</strong> · {selected.area_km2.toFixed(2)} km² · about{' '}
                  {selected.pixels_approx} pixels · seen in {selected.pairs_with_candidate} pairs.
                </p>
                <p>
                  Its outline has more than one ring, so Stage 2 could not measure it. The recorded reason is{' '}
                  <code>{selected.error}</code>. It is shown in grey so it is never mistaken for a measured area.
                </p>
              </>
            )}
            {selected && selected.status === 'MEASURED' && selectedHomePooled && (
              <>
                <p>
                  <strong>{selected.candidate_id}</strong> · {seriesLabel(selectedHomeSeries?.series_key ?? [])} ·{' '}
                  {selected.area_km2.toFixed(2)} km² · about {selected.pixels_approx} pixels · seen in{' '}
                  {selected.pairs_with_candidate} pairs.
                </p>
                <p className="flagged-big-rate">
                  <strong>{formatRate(selectedHomePooled.rate_mm_day)} mm/day</strong>
                  <span> ({formatCmYear(selectedHomePooled.rate_mm_day)} cm/year)</span>
                </p>
                <p>
                  95% interval: {formatRate(selectedHomePooled.ci_95pct_mm_day[0])} to{' '}
                  {formatRate(selectedHomePooled.ci_95pct_mm_day[1])} mm/day — a window-average rate over{' '}
                  {selectedHomePooled.pair_count} pair{selectedHomePooled.pair_count === 1 ? '' : 's'}, not an instant
                  speed.
                </p>
                {isImplausibleRate(selectedHomePooled.rate_mm_day) && (
                  <p className="flagged-warning" role="alert">
                    <strong>Not credible as ground movement.</strong> This rate is more than a metre a day. No slope
                    moves like that without it being visible in the field — the offset tracker is picking up something
                    else here. The number is shown with its interval, but do not quote it as ground movement.
                  </p>
                )}
                <p>
                  What this means: this patch moved at about {formatRate(selectedHomePooled.rate_mm_day)} mm/day
                  relative to the rest of the area, over the pairs used. It is a review candidate, not confirmed
                  displacement — the thresholds are uncalibrated and movement is not confirmed for this run.
                </p>
                {selectedHomeSeries && (
                  <table className="flagged-pairs">
                    <caption>Pair by pair — {seriesLabel(selectedHomeSeries.series_key)}</caption>
                    <thead>
                      <tr>
                        <th scope="col">Pair</th>
                        <th scope="col">Dates</th>
                        <th scope="col">Days</th>
                        <th scope="col">Status</th>
                        <th scope="col">Rate (mm/day)</th>
                        <th scope="col">95% interval</th>
                        <th scope="col">Detect floor</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedHomeSeries.pairs.map((pair) => (
                        <tr key={pair.product_id}>
                          <td>{pair.product_id}</td>
                          <td>
                            {formatPairDate(pair.reference_date)} → {formatPairDate(pair.secondary_date)}
                          </td>
                          <td>{pair.span_days}</td>
                          <td>{pair.status}</td>
                          <td>
                            {pair.interval_rate_mm_day !== undefined
                              ? formatRate(pair.interval_rate_mm_day)
                              : '—'}
                          </td>
                          <td>
                            {pair.interval_rate_95pct_ci_mm_day
                              ? `${formatRate(pair.interval_rate_95pct_ci_mm_day[0])} to ${formatRate(pair.interval_rate_95pct_ci_mm_day[1])}`
                              : '—'}
                          </td>
                          <td>
                            {pair.reader_detect_floor_mm_day !== undefined
                              ? formatRate(pair.reader_detect_floor_mm_day)
                              : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                {selected.goff_series
                  .filter((series) => !series.home_series && series.pooled)
                  .map((series) => (
                    <p key={series.series_key.join('-')} className="flagged-other-series">
                      {seriesLabel(series.series_key)}: {formatRate(series.pooled?.rate_mm_day ?? 0)} mm/day (95%{' '}
                      {formatRate(series.pooled?.ci_95pct_mm_day[0] ?? 0)} to{' '}
                      {formatRate(series.pooled?.ci_95pct_mm_day[1] ?? 0)}, {series.pooled?.pair_count} pair
                      {series.pooled?.pair_count === 1 ? '' : 's'})
                    </p>
                  ))}
                <p className="flagged-note">
                  GUNW velocity is withheld for this area — no compatible repeated network. GOFF and GUNW are never
                  combined into one number.
                </p>
              </>
            )}
          </section>

          <AreaResultPanel
            title="Area you want to measure"
            intro="Draw the area you want to measure on the map. The velocity is pooled from the flagged areas whose centre falls inside what you draw, using the same Stage 2 estimator."
            aggregate={targetAggregate}
            verdict={targetVerdict}
            closed={targetClosed}
          />

          <AreaResultPanel
            title="Stable area to compare it with"
            intro="Draw a stable area to compare it with. Your reference area is not verified stable ground — it is the area you chose to compare against. Without it, the target is measured against the rest of the job area."
            aggregate={referenceAggregate}
            verdict={referenceVerdict}
            closed={referenceClosed}
          />
        </div>

        {relative && (
          <section className="flagged-panel flagged-relative" aria-label="Target minus reference">
            <h2>Target minus reference</h2>
            <p className="flagged-big-rate">
              <strong>{formatRate(relative.rate_mm_day)} mm/day</strong>
              <span> ({formatCmYear(relative.rate_mm_day)} cm/year)</span>
            </p>
            <p>
              95% interval: {formatRate(relative.ci_95pct_mm_day[0])} to{' '}
              {formatRate(relative.ci_95pct_mm_day[1])} mm/day, from {relative.target_pair_count} target pair
              {relative.target_pair_count === 1 ? '' : 's'} and {relative.reference_pair_count} reference pair
              {relative.reference_pair_count === 1 ? '' : 's'}. {targetVerdict.headline}.
            </p>
          </section>
        )}

        <section className="flagged-panel flagged-reading" aria-label="How to read this">
          <h2>How to read this</h2>
          <p>
            <strong>A flagged area</strong> is a patch the screen found with a repeated offset anomaly in at least
            two pairs. It is a review candidate, not confirmed movement.
          </p>
          <p>
            <strong>The velocity</strong> is a window-average rate: the median offset inside the area, minus the
            median of the rest of the area, divided by the days between the two satellite passes — averaged over the
            pairs used, weighted so tighter measurements count more. It is not an instant speed and not a forecast.
          </p>
          <p>
            <strong>The 95% interval</strong> is the range the true rate plausibly falls in. A wide interval means an
            uncertain measurement. If it covers zero, no movement is established — which does not prove the ground is
            still.
          </p>
          <p>
            <strong>Below the detect floor</strong> means the rate is smaller than the smallest rate the reader can
            reliably detect for that pair. It is reported with its interval, not hidden and not treated as zero.
          </p>
          <p>
            <strong>GUNW</strong> (line-of-sight velocity) is withheld throughout — there is no repeated network to
            build it from. GOFF range and GUNW line-of-sight are never averaged into one number.
          </p>
        </section>

        <footer className="flagged-provenance">
          <p>
            Data: run #16 (<a href={RUN_URL}>GitHub Actions run 46733755242</a>), job{' '}
            <code>{provenance.job_id}</code>, {formatWindow(provenance.window.start_date, provenance.window.end_date)}
            , science {provenance.science_revision_short}, flagging policy v1.0 (uncalibrated, exploratory). Copied from
            the run&rsquo;s result files ({provenance.derived_from.join(', ')}); artifact SHA-256{' '}
            <code>{provenance.artifact_sha256.slice(0, 16)}…</code>
          </p>
          <p>
            This page is a real-data view of that run, not a validated dashboard result — the dashboard criteria D-1 to
            D-6 are not all met (the mask is not stored with the job record). A processing PASS confirms structural and
            provenance checks, not independent geophysical accuracy.
          </p>
        </footer>
      </div>
    </div>
  );
}
