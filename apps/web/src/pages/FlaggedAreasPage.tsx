import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { importLibrary } from '@googlemaps/js-api-loader';
import { configureGoogleMaps } from '../googleMapsLoader';
import { resolveFlaggedAreasPlace } from '../flaggedAreas/flaggedAreasPlaces';
import {
  DEFAULT_FLAGGING_RULE,
  FLAGGING_RULES,
  adoptedTargetAfterRuleChange,
  adoptTargetRing,
  adoptionBlockedReason,
  aggregateDrawnArea,
  countsLine,
  formatCmYear,
  formatRate,
  formatWindow,
  geometryRings,
  homeSeriesPooled,
  isImplausibleRate,
  relativeMovement,
  resolveFlaggedClick,
  ruleCounts,
  verdictForDrawnArea,
  visiblePolygons,
  type AreaAggregate,
  type AreaVerdict,
  type FlaggedPolygonRecord,
  type FlaggingRule,
  type LonLat,
  type RuleCounts,
} from '../flaggedAreas/flaggedAreaMath';
import { flaggedAreasMapOptions, flaggedPolygonStyle } from '../flaggedAreas/flaggedAreaMap';
import {
  archiveEntryForPlace,
  collapseMarkerInfoWindowHtml,
  collapseMarkerStyle,
  markerStatusLabel,
  markerVisualKind,
  type ProcessingArchiveEntry,
} from '../flaggedAreas/processingArchive';
import {
  DETACHMENT_AREA_WKT,
  STABLE_GROUND_CONTROL_01_WKT,
  STABLE_GROUND_CONTROL_02_WKT,
  UNOSAT_DETACHMENT_AREA_WKT,
} from '../flaggedAreas/predefinedAreas';
import { formatWktPolygon, parseWktPolygon } from '../flaggedAreas/wktPolygon';
import './FlaggedAreasPage.css';

/**
 * The page shows one place's run at a time (?place=, Langtang by
 * default). The data, run label and run link resolve inside the
 * component (see flaggedAreasPlaces.ts); the Langtang-only copy below
 * is gated behind isLangtang so no other place inherits it.
 */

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

/**
 * The flagging-rule switch. Both rules read the same run's data; the
 * rule only decides which polygons are shown and measured, by their
 * pixel count. The counts come from the data, so they cannot drift from
 * what the map shows. Kept as its own component so the two states can be
 * rendered and checked without a map. Shown only for Langtang: the
 * standing notes name the Langtang calibration runs.
 */
export function FlaggingRuleToggle({
  rule,
  counts,
  onChange,
}: {
  rule: FlaggingRule;
  counts: Record<FlaggingRule, RuleCounts>;
  onChange: (rule: FlaggingRule) => void;
}) {
  const order: FlaggingRule[] = ['12px', '10px'];
  return (
    <div className="flagged-rule-toggle" role="group" aria-label="Flagging rule">
      <span className="flagged-rule-label">Flagging rule:</span>
      {order.map((option) => (
        <button
          key={option}
          type="button"
          aria-pressed={rule === option}
          className={rule === option ? 'is-active' : ''}
          onClick={() => onChange(option)}
        >
          {FLAGGING_RULES[option].shortLabel} · {counts[option].total} flagged,{' '}
          {counts[option].measured} measured
        </button>
      ))}
      <p className="flagged-rule-note">{FLAGGING_RULES[rule].standingNote}</p>
    </div>
  );
}

/**
 * The collapse-zone switch for the flagged-areas map. The collapse
 * marker comes from the processing archive entry for this place — never
 * invented here. Kept as its own component so the two states can be
 * rendered and checked without a map. The page's Google Maps marker
 * clicks do NOT fire the map's click listener, so the marker cannot
 * steal draw corners — drawing is unaffected.
 */
export function CollapseZoneToggle({
  entry,
  checked,
  onChange,
}: {
  entry: ProcessingArchiveEntry | null;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  const hasMarker = entry !== null && entry.marker !== null;
  return (
    <div className="flagged-collapse-toggle" role="group" aria-label="Collapse zone">
      <label>
        <input
          type="checkbox"
          checked={checked && entry?.marker != null}
          disabled={!hasMarker}
          onChange={(event) => onChange(event.target.checked)}
        />
        {' Show collapse zone'}
      </label>
      <span className="flagged-collapse-note">
        {entry && hasMarker
          ? `${markerStatusLabel(entry)} — ${entry.eventDate}. ${entry.markerSource}`
          : entry
            ? `No collapse marker for this place — ${entry.markerNote}`
            : 'No verified collapse point exists for this place.'}
      </span>
    </div>
  );
}

export function AreaResultPanel({
  title,
  intro,
  aggregate,
  verdict,
  closed,
  source = 'drawn',
  appliedWkt = null,
  adoptedId = null,
  tone,
}: {
  title: string;
  intro: string;
  aggregate: AreaAggregate;
  verdict: AreaVerdict;
  /** True once the area has been drawn and closed. A closed area that
   * holds nothing must say so, not fall back to the pre-draw prompt. */
  closed: boolean;
  /** 'pasted' when the area came from a WKT paste: the wording then says
   * "the polygon you pasted" instead of "the area you drew". 'adopted'
   * when the area is a flagged polygon clicked on the map while drawing
   * the target: the wording then says "the flagged area you chose" and
   * the panel names the flagged area. */
  source?: 'drawn' | 'pasted' | 'adopted';
  /** The exact WKT being measured, shown back so the researcher sees
   * what the number rests on. Only set when source is 'pasted'. */
  appliedWkt?: string | null;
  /** The flagged area adopted as this target, shown back so the
   * researcher sees which area the number rests on. Only set when
   * source is 'adopted'. */
  adoptedId?: string | null;
  /** Instrument tone for the panel: the target panel carries the amber
   * edge, the reference panel the blue edge. Presentation only. */
  tone?: 'target' | 'reference';
}) {
  const pooled = aggregate.pooled;
  const areaWords = source === 'pasted'
    ? 'the polygon you pasted'
    : source === 'adopted'
      ? 'the flagged area you chose'
      : 'the area you drew';
  const appliedWktLine = appliedWkt ? (
    <p className="flagged-wkt-applied">
      Measuring exactly this polygon: <code>{appliedWkt}</code>
    </p>
  ) : null;
  const adoptedLine = adoptedId ? (
    <p className="flagged-adopted">
      Measuring flagged area <strong>{adoptedId}</strong> — the polygon you clicked on the map.
    </p>
  ) : null;
  const panelClass = tone ? `flagged-panel flagged-panel-${tone}` : 'flagged-panel';
  const holdsWords = source === 'pasted'
    ? 'The polygon you pasted holds'
    : source === 'adopted'
      ? 'The flagged area you chose holds'
      : 'The area you drew holds';
  if (!pooled && aggregate.polygonCount === 0) {
    if (closed) {
      return (
        <section className={panelClass} aria-label={title}>
          <h2>{title}</h2>
          <VerdictBadge verdict={verdict} />
          <p>
            No measured flagged area falls inside {areaWords}, so there is nothing to measure here. Try a
            larger {source === 'pasted' ? 'polygon' : 'area'}, or one that covers a flagged area on the map.
          </p>
          {adoptedLine}
          {appliedWktLine}
        </section>
      );
    }
    return (
      <section className={panelClass} aria-label={title}>
        <h2>{title}</h2>
        <p>{intro}</p>
      </section>
    );
  }
  if (!pooled) {
    if (aggregate.measuredPolygonCount === 0) {
      return (
        <section className={panelClass} aria-label={title}>
          <h2>{title}</h2>
          <VerdictBadge verdict={verdict} />
          <p>
            {holdsWords}{' '}
            {aggregate.invalidPolygonCount} flagged area
            {aggregate.invalidPolygonCount === 1 ? '' : 's'}, but none of {aggregate.invalidPolygonCount === 1 ? 'it has' : 'them have'} a
            measured velocity, so there is nothing to show. That is not the same as zero movement — it means nothing was
            measured here.
          </p>
          {adoptedLine}
          {appliedWktLine}
        </section>
      );
    }
    return (
      <section className={panelClass} aria-label={title}>
        <h2>{title}</h2>
        <VerdictBadge verdict={verdict} />
        <p>
          {holdsWords}{' '}
          {aggregate.measuredPolygonCount} measured flagged area
          {aggregate.measuredPolygonCount === 1 ? '' : 's'}, but none of their pairs produced a rate, so there is
          nothing to show. That is not the same as zero movement — it means nothing was measured here.
        </p>
        {adoptedLine}
        {appliedWktLine}
      </section>
    );
  }
  return (
    <section className={panelClass} aria-label={title}>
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
      {adoptedLine}
      {appliedWktLine}
      <p>{verdict.explanation}</p>
    </section>
  );
}

/**
 * One WKT input block: a textarea, an apply button and pre-fill buttons
 * for one role (target or reference). The block only collects and applies
 * text — the measurement itself is the same aggregation the drawn areas
 * use, driven by the ring state in FlaggedAreasPage.
 */
function WktInputBlock({
  role,
  title,
  text,
  error,
  prefill,
  note,
  onTextChange,
  onApply,
  onPrefill,
}: {
  role: DrawRole;
  title: string;
  text: string;
  error: string;
  prefill: { label: string; wkt: string }[];
  note: string;
  onTextChange: (text: string) => void;
  onApply: () => void;
  onPrefill: (wkt: string) => void;
}) {
  return (
    <section className={`flagged-wkt-block is-${role}`} aria-label={title}>
      <h3>{title}</h3>
      <label htmlFor={`flagged-wkt-${role}`}>Paste the {role === 'target' ? 'target' : 'reference'} polygon (WKT)</label>
      <textarea
        id={`flagged-wkt-${role}`}
        value={text}
        onChange={(event) => onTextChange(event.target.value)}
        placeholder="POLYGON((85.54 28.27, 85.55 28.27, 85.55 28.28, 85.54 28.28, 85.54 28.27))"
        rows={3}
        spellCheck={false}
      />
      <div className="flagged-wkt-actions">
        <button type="button" onClick={onApply}>
          Use this polygon
        </button>
        {prefill.map((item) => (
          <button key={item.label} type="button" onClick={() => onPrefill(item.wkt)}>
            {item.label}
          </button>
        ))}
      </div>
      {error && (
        <p className="flagged-wkt-error" role="alert">
          {error}
        </p>
      )}
      <p className="flagged-wkt-note">{note}</p>
    </section>
  );
}

export function FlaggedAreasPage() {
  // No window during a server-side render (or in the page tests, which
  // render the component without one): fall back to the default place,
  // Langtang, exactly as a plain /flagged-areas visit does.
  const place = useMemo(
    () => resolveFlaggedAreasPlace(typeof window === 'undefined' ? '' : window.location.search),
    [],
  );
  const data = place.data;
  const isLangtang = place.isLangtang;
  const RUN_URL = place.runUrl;
  // The processing archive entry for this place, if one links to this
  // viewer: its collapse marker is drawn on the same map as the flagged
  // areas. Null for a place no entry links to — nothing is invented.
  const archiveEntry = useMemo(() => archiveEntryForPlace(place.slug), [place.slug]);
  // The collapse zone shows by default, so entering the view shows the
  // flagged areas and the collapse area together at once; unchecking
  // hides the marker.
  const collapseZoneStyle = useMemo(
    () => (archiveEntry?.marker ? collapseMarkerStyle(markerVisualKind(archiveEntry)) : null),
    [archiveEntry],
  );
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
  const [showCollapseZone, setShowCollapseZone] = useState(true);
  // Which flagging rule the page shows. Both rules read the same run's
  // data; the rule only filters by pixel count. The default is the
  // 12-pixel rule (DEFAULT_FLAGGING_RULE, one line to flip) — called
  // calibrated only for Langtang, where the calibration runs back it.
  const [flaggingRule, setFlaggingRule] = useState<FlaggingRule>(DEFAULT_FLAGGING_RULE);
  const visible = useMemo(() => visiblePolygons(data.polygons, flaggingRule), [data, flaggingRule]);
  const counts = useMemo(
    () => ({
      '12px': ruleCounts(data.polygons, '12px'),
      '10px': ruleCounts(data.polygons, '10px'),
    }),
    [data],
  );
  const shownCounts = counts[flaggingRule];

  /** Switching rules hides polygons below the new minimum; a selected
   *  polygon that disappears must not stay selected with no outline.
   *  An adopted target whose polygon disappears is cleared the same
   *  way, with a plain message saying why — the outline is gone, so
   *  there is nothing left to measure. */
  const changeFlaggingRule = (rule: FlaggingRule) => {
    setFlaggingRule(rule);
    const next = visiblePolygons(data.polygons, rule);
    setSelectedId((current) => {
      if (!current) return current;
      return next.some((polygon) => polygon.candidate_id === current) ? current : null;
    });
    if (adoptedTargetId && adoptedTargetAfterRuleChange(adoptedTargetId, next) === null) {
      const hiddenId = adoptedTargetId;
      setAdoptedTargetId(null);
      setTargetRing([]);
      setTargetClosed(false);
      setAreaSource((sources) => ({ ...sources, target: 'drawn' }));
      setDrawNote(
        `${hiddenId} is hidden by the ${FLAGGING_RULES[rule].shortLabel} rule, so the target was cleared. Switch back to the other rule to measure it again.`,
      );
    }
  };
  const [drawingRole, setDrawingRole] = useState<DrawRole | null>(null);
  const [targetRing, setTargetRing] = useState<LonLat[]>([]);
  const [targetClosed, setTargetClosed] = useState(false);
  const [referenceRing, setReferenceRing] = useState<LonLat[]>([]);
  const [referenceClosed, setReferenceClosed] = useState(false);
  const [drawNote, setDrawNote] = useState('');
  // The flagged area adopted as the target, if any: clicking a measured
  // flagged area while drawing the target makes its polygon the target.
  // Null when the target was drawn or pasted instead.
  const [adoptedTargetId, setAdoptedTargetId] = useState<string | null>(null);
  // WKT input: the pasted text and any parse error per role, and whether
  // the current area came from a paste ('pasted') or from the map
  // ('drawn'). The panels say "the polygon you pasted" only for 'pasted',
  // and show the exact WKT being measured.
  const [wktText, setWktText] = useState<Record<DrawRole, string>>({ target: '', reference: '' });
  const [wktError, setWktError] = useState<Record<DrawRole, string>>({ target: '', reference: '' });
  const [areaSource, setAreaSource] = useState<Record<DrawRole, 'drawn' | 'pasted' | 'adopted'>>({
    target: 'drawn',
    reference: 'drawn',
  });

  const drawingRoleRef = useRef<DrawRole | null>(null);
  drawingRoleRef.current = drawingRole;
  const targetRingRef = useRef(targetRing);
  targetRingRef.current = targetRing;
  const referenceRingRef = useRef(referenceRing);
  referenceRingRef.current = referenceRing;

  const aoiRing = useMemo(() => parseAoiWkt(data.aoi_wkt), [data]);
  const selected = useMemo(
    () => visible.find((polygon) => polygon.candidate_id === selectedId) ?? null,
    [selectedId, visible],
  );
  const targetAggregate = useMemo(
    () => aggregateDrawnArea(visible, targetClosed ? targetRing : null, adoptedTargetId),
    [visible, targetRing, targetClosed, adoptedTargetId],
  );
  const referenceAggregate = useMemo(
    () => aggregateDrawnArea(visible, referenceClosed ? referenceRing : null),
    [visible, referenceRing, referenceClosed],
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
  // The exact WKT being measured, derived from the live ring so it stays
  // true even if a pasted polygon is later edited on the map (editing
  // flips the source back to 'drawn', below). Only shown for pasted areas.
  const targetAppliedWkt =
    areaSource.target === 'pasted' && targetClosed ? formatWktPolygon(targetRing) : null;
  const referenceAppliedWkt =
    areaSource.reference === 'pasted' && referenceClosed ? formatWktPolygon(referenceRing) : null;

  /**
   * Adopt a measured flagged polygon as the target: its own outline
   * becomes the target ring, so the target panel measures exactly that
   * area with the same Stage 2 estimator as a drawn or pasted area.
   * The polygon stays selected too, so its per-pair breakdown remains
   * visible in the selected-area panel. Drawing ends: the target is
   * set, there is nothing left to draw. Stable across renders (only
   * state setters) so the map listeners can hold it.
   */
  const adoptTarget = useCallback((polygon: FlaggedPolygonRecord) => {
    const ring = adoptTargetRing(polygon);
    if (!ring) return;
    setTargetRing(ring);
    setTargetClosed(true);
    setAreaSource((sources) => ({ ...sources, target: 'adopted' }));
    setAdoptedTargetId(polygon.candidate_id);
    setSelectedId(polygon.candidate_id);
    setDrawingRole(null);
    setDrawNote('');
  }, []);

  /**
   * One click on a flagged polygon, routed by mode (see
   * resolveFlaggedClick in flaggedAreaMath): idle clicks select for
   * viewing; target-draw clicks adopt a measured polygon or, for an
   * invalid one, select it so its no-velocity message shows; reference
   * clicks never happen — the polygons are not clickable while the
   * reference is being drawn, so the tap adds a draw corner instead.
   * Reads the mode from a ref: the map listeners are attached once per
   * map/visible set, so they must see the live mode at click time.
   */
  const handleFlaggedClick = useCallback(
    (polygon: FlaggedPolygonRecord) => {
      const decision = resolveFlaggedClick(drawingRoleRef.current, polygon);
      if (decision === 'ignore') return;
      if (decision === 'adopt') {
        adoptTarget(polygon);
        return;
      }
      // A measured polygon with holes or several parts cannot be
      // adopted as a single-ring target; say so plainly instead of
      // silently doing nothing on the click.
      if (drawingRoleRef.current === 'target') {
        const blocked = adoptionBlockedReason(polygon);
        if (blocked) setDrawNote(blocked);
      }
      setSelectedId(polygon.candidate_id);
    },
    [adoptTarget],
  );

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
    for (const polygon of visible) {
      const created: google.maps.Polygon[] = [];
      const hitCreated: google.maps.Polygon[] = [];
      for (const ring of geometryRings(polygon)) {
        const overlay = new google.maps.Polygon({
          paths: ring.map(([lng, lat]) => ({ lng, lat })),
          ...flaggedPolygonStyle(polygon, false, false),
          map,
        });
        listeners.push(overlay.addListener('click', () => handleFlaggedClick(polygon)));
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
        hitListeners.push(hit.addListener('click', () => handleFlaggedClick(polygon)));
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
  }, [map, aoiRing, visible, handleFlaggedClick]);

  /**
   * The collapse-zone marker: the archive entry's verified marker drawn
   * on the same map as the flagged areas, so the flagged area and the
   * collapse area are visible in one place. Same circle-icon style as
   * the archive map (processingArchiveMap.tsx). The marker click does
   * NOT fire the map's click listener, so it cannot steal draw corners
   * — drawing is unaffected. Recreating the marker on toggle matches
   * the page's overlay patterns.
   */
  useEffect(() => {
    if (!map || !archiveEntry?.marker) return undefined;
    if (!showCollapseZone) return undefined;
    const style = collapseMarkerStyle(markerVisualKind(archiveEntry));
    if (!style) return undefined;
    const marker = new google.maps.Marker({
      map,
      position: { lat: archiveEntry.marker.lat, lng: archiveEntry.marker.lng },
      zIndex: 90,
      icon: {
        path: google.maps.SymbolPath.CIRCLE,
        scale: 8,
        fillColor: style.fillColor,
        fillOpacity: 1,
        strokeColor: style.strokeColor,
        strokeWeight: 2,
      },
      label: {
        text: archiveEntry.runLabel,
        color: style.fillColor,
        fontSize: '11px',
        fontWeight: '700',
      },
      title: `${archiveEntry.place} — ${archiveEntry.runLabel}`,
      optimized: true,
    });
    const info = new google.maps.InfoWindow();
    const listener = marker.addListener('click', () => {
      info.setContent(collapseMarkerInfoWindowHtml(archiveEntry));
      info.open({ map, anchor: marker });
    });
    return () => {
      listener.remove();
      info.close();
      marker.setMap(null);
    };
  }, [map, archiveEntry, showCollapseZone]);

  useEffect(() => {
    for (const polygon of visible) {
      const overlays = flaggedOverlaysRef.current.get(polygon.candidate_id) ?? [];
      for (const overlay of overlays) {
        overlay.setOptions(
          flaggedPolygonStyle(polygon, polygon.candidate_id === selectedId, drawingRole === 'reference'),
        );
      }
    }
    // The hit copies must go quiet only while the REFERENCE is being
    // drawn: a reference tap near a polygon must add a corner, not
    // select it — a reference is drawn, never picked. While the TARGET
    // is being drawn the polygons stay clickable, so a tap on one
    // adopts it as the target instead of adding a corner.
    const clickable = drawingRole !== 'reference';
    for (const list of flaggedHitOverlaysRef.current.values()) {
      for (const overlay of list) {
        overlay.setOptions({ clickable });
      }
    }
  }, [selectedId, drawingRole, visible]);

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
            // A corner dragged on the map after a paste means the polygon
            // is no longer exactly what was pasted — it counts as
            // hand-edited from then on, and the pasted WKT is not shown.
            if (role === 'target') {
              setTargetRing(next);
              setAreaSource((sources) => ({ ...sources, target: 'drawn' }));
            } else {
              setReferenceRing(next);
              setAreaSource((sources) => ({ ...sources, reference: 'drawn' }));
            }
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
      // Starting a draw replaces an adopted target.
      setAdoptedTargetId(null);
    } else {
      setReferenceRing([]);
      setReferenceClosed(false);
    }
    // A hand-drawn area replaces any pasted one.
    setAreaSource((sources) => ({ ...sources, [role]: 'drawn' }));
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
      setAdoptedTargetId(null);
    } else {
      setReferenceRing([]);
      setReferenceClosed(false);
    }
    setAreaSource((sources) => ({ ...sources, [role]: 'drawn' }));
    if (drawingRole === role) setDrawingRole(null);
  };

  const fitMapToRing = (ring: LonLat[]) => {
    const instance = mapRef.current;
    if (!instance || ring.length === 0) return;
    const bounds = new google.maps.LatLngBounds();
    ring.forEach(([lng, lat]) => bounds.extend({ lng, lat }));
    if (!bounds.isEmpty()) instance.fitBounds(bounds, 48);
  };

  /**
   * Apply a WKT polygon as the area for one role. A bad paste is rejected
   * with the parser's error and nothing changes; a good one sets the same
   * ring state the hand-drawn flow uses, so the overlay, the panels and
   * the relative movement all run exactly as for a drawn area, and the
   * map zooms to the polygon. Works without a map too — the measurement
   * does not need the map, only the fit does.
   */
  const applyWkt = (role: DrawRole, text: string) => {
    const parsed = parseWktPolygon(text);
    if (!parsed.ok) {
      setWktError((errors) => ({ ...errors, [role]: parsed.error }));
      return;
    }
    setWktError((errors) => ({ ...errors, [role]: '' }));
    setWktText((texts) => ({ ...texts, [role]: text }));
    if (role === 'target') {
      setTargetRing(parsed.ring);
      setTargetClosed(true);
      // A paste replaces an adopted target.
      setAdoptedTargetId(null);
    } else {
      setReferenceRing(parsed.ring);
      setReferenceClosed(true);
    }
    setAreaSource((sources) => ({ ...sources, [role]: 'pasted' }));
    if (drawingRole === role) setDrawingRole(null);
    setDrawNote('');
    fitMapToRing(parsed.ring);
  };

  const drawingVertices = drawingRole === 'target' ? targetRing.length : referenceRing.length;
  const selectedHomeSeries = selected?.goff_series.find((series) => series.home_series) ?? null;

  return (
    <div className="flagged-areas-page">
      <div className="flagged-areas-inner">
        <header className="flagged-header">
          <p className="section-eyebrow">{place.eyebrow}</p>
          <h1>Flagged areas — what moved, and how fast</h1>
          <p>
            {place.runLabel} · {formatWindow(provenance.window.start_date, provenance.window.end_date)} · science{' '}
            {provenance.science_revision_short} · flagging policy v2.0 data · {shownCounts.total} flagged areas,{' '}
            {shownCounts.measured} measured, {shownCounts.invalid} without a velocity — showing the{' '}
            {isLangtang ? FLAGGING_RULES[flaggingRule].longLabel : '12-pixel screening'} rule.
          </p>
        </header>

        {isLangtang ? (
          <FlaggingRuleToggle rule={flaggingRule} counts={counts} onChange={changeFlaggingRule} />
        ) : (
          <p className="flagged-rule-note">
            Screening rule (policy v2.0): 12 pixels minimum. The thresholds are not calibrated, so every flagged
            area is a review candidate, not confirmed movement.
          </p>
        )}

        <div className="flagged-honesty" role="note">
          <strong>Read this first — exploratory result, not a confirmed finding.</strong>{' '}
          {isLangtang ? (
            <>
              {flaggingRule === '12px'
                ? `The 12-pixel rule is calibrated — the calibration re-runs flagged nothing on stable ground — but these ${shownCounts.total} areas are still review candidates, not confirmed displacement, and movement is not confirmed for this run.`
                : `The 10-pixel rule is not calibrated — it flagged one 11-pixel patch on stable ground in the calibration runs. These ${shownCounts.total} areas are review candidates, not confirmed displacement, and movement is not confirmed for this run.`}{' '}
              GUNW velocity is withheld for every area. The published detachment point (Wang et al. 2026) is not
              covered — the nearest flagged edge is 1.42 km away.
            </>
          ) : (
            <>
              The thresholds are not calibrated. {provenance.honesty.validation}{' '}
              {provenance.honesty.detachment_coverage}
            </>
          )}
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
            <span className="flagged-draw-options">
              Target: click any flagged area on the map to measure it, or draw your own area. Reference: draw a
              polygon in a stable area — flagged areas cannot be chosen as the reference.
            </span>
            {drawingRole && (
              <>
                <span className="flagged-draw-hint">
                  {drawingRole === 'target'
                    ? `Drawing the target area. Tap a flagged area to measure it, or tap the map to add corners (${drawingVertices} so far), then close the area.`
                    : `Drawing the reference area. Tap the map to add corners (${drawingVertices} so far), then close the area.`}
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
          <CollapseZoneToggle
            entry={archiveEntry}
            checked={showCollapseZone}
            onChange={setShowCollapseZone}
          />
          <div
            className="flagged-map"
            ref={mapElementRef}
            role="application"
            aria-label={
              isLangtang
                ? 'Map of flagged areas from run 23, Langtang'
                : `Map of flagged areas from ${place.runLabel}, ${place.label}`
            }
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
            {archiveEntry?.marker && collapseZoneStyle && (
              <span>
                <i
                  className="is-collapse"
                  style={{
                    backgroundColor: collapseZoneStyle.fillColor,
                    borderColor: collapseZoneStyle.strokeColor,
                  }}
                />{' '}
                Collapse zone — {markerStatusLabel(archiveEntry)}
              </span>
            )}
          </div>

          <div className="flagged-wkt" aria-label="Paste an exact polygon">
            <h2>Or paste an exact polygon (WKT)</h2>
            <p>
              Drawing by hand is never exact. Paste a polygon in WKT format — POLYGON((longitude latitude, ...)) —
              and the measurement uses exactly that polygon, with the same estimator and the same panels. Drawing
              still works as before.
            </p>
            <div className="flagged-wkt-grid">
              <WktInputBlock
                role="target"
                title="Target area — exact polygon"
                text={wktText.target}
                error={wktError.target}
                prefill={
                  isLangtang
                    ? [
                        { label: 'Langtang detachment area', wkt: DETACHMENT_AREA_WKT },
                        { label: 'UNOSAT detachment outline (paper)', wkt: UNOSAT_DETACHMENT_AREA_WKT },
                      ]
                    : []
                }
                note={
                  isLangtang
                    ? 'Two detachment pre-fills, and they are different ground. The Langtang detachment area is a 1 km square around the published point (Wang et al. 2026: 28.2801° N, 85.5496° E, 5,308 m) — the paper gives a point, not a polygon. Expect no measured area there: no flagged polygon covers it (nearest flagged edge 1.42 km away). The UNOSAT detachment outline is the mapped detachment from Kutoğlu et al. (2026), Remote Sensing 18(21), 3727: in this run it holds one measured area and returns about 10.25 mm/day. The paper itself reports +24.85 mm eastward and −19.03 mm vertical over its final pre-event 24-day window — component displacements over one window, a different quantity measured a different way, so the two numbers are not expected to match.'
                    : 'No pre-filled polygons for this place — paste a WKT polygon to measure it.'
                }
                onTextChange={(text) => setWktText((texts) => ({ ...texts, target: text }))}
                onApply={() => applyWkt('target', wktText.target)}
                onPrefill={(wkt) => applyWkt('target', wkt)}
              />
              <WktInputBlock
                role="reference"
                title="Reference area — exact polygon"
                text={wktText.reference}
                error={wktError.reference}
                prefill={
                  isLangtang
                    ? [
                        { label: 'Stable-ground control 01', wkt: STABLE_GROUND_CONTROL_01_WKT },
                        { label: 'Stable-ground control 02', wkt: STABLE_GROUND_CONTROL_02_WKT },
                      ]
                    : []
                }
                note={
                  isLangtang
                    ? 'Measured stable ground from the calibration runs: control 02 (2.543 km², 4,304 m from the nearest scar edge) flagged nothing in run #18 and holds no flagged area in this run either — expect no reference rate there, and that is what quiet ground looks like. Control 01 sits closer to the scar and flagged one 11 px component in run #17, and in this run it holds one measured flagged area (A098 C011, about 85 mm/day pooled), so pasting it as a reference returns a rate: it is not quiet ground in this run.'
                    : 'No pre-filled stable-ground controls for this place — paste a WKT polygon to compare against.'
                }
                onTextChange={(text) => setWktText((texts) => ({ ...texts, reference: text }))}
                onApply={() => applyWkt('reference', wktText.reference)}
                onPrefill={(wkt) => applyWkt('reference', wkt)}
              />
            </div>
          </div>
        </div>

        <div className="flagged-select-row">
          <label htmlFor="flagged-area-select">Or choose a flagged area from the list:</label>
          <p className="flagged-rule-note">{data.candidate_list_order.note}</p>
          <select
            id="flagged-area-select"
            value={selectedId ?? ''}
            onChange={(event) => setSelectedId(event.target.value || null)}
          >
            <option value="">— No area selected —</option>
            {visible.map((polygon) => {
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
          <section className="flagged-panel flagged-panel-selected" aria-label="Selected flagged area">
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
                  displacement —{' '}
                  {flaggingRule === '12px'
                    ? isLangtang
                      ? 'the 12-pixel rule is calibrated, but movement is not confirmed for this run.'
                      : 'the 12-pixel screening rule is not calibrated, and movement is not confirmed for this run.'
                    : 'the 10-pixel rule is uncalibrated and movement is not confirmed for this run.'}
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
            intro="Draw the area you want to measure on the map, or paste its exact polygon (WKT) below the map. The velocity is pooled from the flagged areas whose centre falls inside it, using the same Stage 2 estimator."
            aggregate={targetAggregate}
            verdict={targetVerdict}
            closed={targetClosed}
            source={areaSource.target}
            appliedWkt={targetAppliedWkt}
            adoptedId={areaSource.target === 'adopted' ? adoptedTargetId : null}
            tone="target"
          />

          <AreaResultPanel
            title="Stable area to compare it with"
            intro={
              isLangtang
                ? 'Draw a stable area to compare it with, or paste its exact polygon (WKT) below the map — a control polygon is verified stable ground from the calibration runs. Without it, the target is measured against the rest of the job area.'
                : 'Draw a stable area to compare it with, or paste its exact polygon (WKT) below the map. Without it, the target is measured against the rest of the job area.'
            }
            aggregate={referenceAggregate}
            verdict={referenceVerdict}
            closed={referenceClosed}
            source={areaSource.reference}
            appliedWkt={referenceAppliedWkt}
            tone="reference"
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
          <p>
            <strong>The flagging rule</strong> decides which areas count as flagged, by size:{' '}
            {isLangtang ? (
              <>
                12 pixels minimum is the calibrated rule — the calibration re-runs flagged nothing on stable
                ground — and this run was flagged under it. 10 pixels is the exploratory rule, which flagged one
                11-pixel patch on stable ground in the calibration runs. Switching the rule switches the map, the
                list, and every measurement on this page to the same rule; the underlying run does not change. On
                this run both rules show the same 46 areas: no areas drop out at 12 pixels, and the D149-track
                candidate (11 pixels, 158.25 mm/day) is not in this run.
              </>
            ) : (
              <>
                12 pixels minimum is the screening rule. The thresholds are not calibrated — the system is
                NOT_CALIBRATED — so every flagged area is a review candidate, not confirmed movement. The
                underlying run does not change.
              </>
            )}
          </p>
          <p>
            <strong>Pasting a polygon (WKT)</strong> measures exactly the polygon you typed — same estimator, same
            panels. The polygon you pasted is shown back in the panel, so you can check the measurement used what
            you typed. If you drag a corner of a pasted polygon on the map afterwards, it counts as hand-edited from
            then on.
          </p>
        </section>

        <footer className="flagged-provenance">
          <p>
            Data: {isLangtang ? 'run #23' : place.runLabel} (<a href={RUN_URL}>GitHub Actions run {provenance.run_id}</a>), job{' '}
            <code>{provenance.job_id}</code>, {formatWindow(provenance.window.start_date, provenance.window.end_date)}
            , science {provenance.science_revision_short}, flagging policy v2.0{' '}
            {isLangtang ? '(calibrated)' : '(not calibrated)'}. Copied from the run&rsquo;s result files (
            {provenance.derived_from.join(', ')})
            {provenance.artifact_sha256 ? (
              <>
                ; artifact SHA-256 <code>{provenance.artifact_sha256.slice(0, 16)}…</code>
              </>
            ) : (
              '; artifact SHA-256 was not recorded for this run'
            )}
            .
          </p>
          <p>
            This page is a real-data view of that run, not a validated dashboard result — the dashboard criteria D-1 to
            D-6 are not all met (the mask is not stored with the job record). A processing PASS confirms structural and
            provenance checks, not independent geophysical accuracy.{' '}
            {isLangtang
              ? 'The rule switch shows the same run under the 12-pixel (calibrated, policy v2.0) or 10-pixel (exploratory, policy v1.0) minimum; it does not re-run anything.'
              : 'The thresholds are not calibrated; it does not re-run anything.'}
          </p>
        </footer>
      </div>
    </div>
  );
}
