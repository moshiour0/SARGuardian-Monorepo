/**
 * Public processing archive: every Find Displacements run screened for
 * a landslide or glacier-collapse event, grouped PROGRAM then
 * EXPLORATORY. This section is static — it does not need sign-in and
 * does not touch the account archive above it. Filterable by kind and
 * by place; the map shows the collapse markers of the listed entries.
 */
import { useMemo, useState } from 'react';
import {
  PROCESSING_ARCHIVE,
  entriesByKind,
  entriesWithoutMarkers,
  flaggedAreasUrl,
  formatLatLng,
  githubRunUrl,
  markerStatusLabel,
  type ArchiveKind,
  type ProcessingArchiveEntry,
} from './processingArchive';
import { ProcessingArchiveMap } from './processingArchiveMap';

type KindFilter = 'ALL' | ArchiveKind;

function formatWindow(entry: ProcessingArchiveEntry): string {
  return `${entry.windowStart} – ${entry.windowEnd}`;
}

function ArchiveEntryCard({ entry }: { entry: ProcessingArchiveEntry }) {
  const viewerUrl = flaggedAreasUrl(entry);
  return (
    <article className="archive-item">
      <div className="archive-item-main">
        <div className="archive-item-topline">
          <span
            className={`archive-state${entry.kind === 'PROGRAM' ? ' archive-state-succeeded' : ''}`}
          >
            {entry.kind === 'PROGRAM' ? 'Program' : 'Exploratory'}
          </span>
          <span className="archive-job-id">
            {entry.runLabel} · run {entry.githubRunId}
          </span>
        </div>
        <h3>{entry.place}</h3>
        <p>
          {formatWindow(entry)} · {entry.flaggedCount} flagged, {entry.measuredCount} measured
          {entry.rateRange ? ` · ${entry.rateRange}` : ''}
        </p>
        <p>{entry.status}</p>
        <p>
          <strong>Collapse marker: {markerStatusLabel(entry)}.</strong>{' '}
          {entry.marker
            ? `${formatLatLng(entry.marker.lat, entry.marker.lng)} — ${entry.markerSource}. Event: ${entry.eventDate}.`
            : `${entry.eventDate}. `}
          {entry.markerNote}
        </p>
        {entry.kind === 'EXPLORATORY' && (
          <p>
            <strong>Exploratory — not program evidence.</strong>
          </p>
        )}
      </div>
      <div className="archive-item-actions">
        <a
          className="section-action secondary"
          href={githubRunUrl(entry.githubRunId)}
          target="_blank"
          rel="noreferrer"
        >
          GitHub run
        </a>
        {viewerUrl ? (
          <a className="section-action secondary" href={viewerUrl}>
            Flagged-areas view
          </a>
        ) : (
          <span className="archive-result-unavailable">{entry.polygonsNote}</span>
        )}
      </div>
    </article>
  );
}

export function ProcessingArchiveSection() {
  const [kindFilter, setKindFilter] = useState<KindFilter>('ALL');
  const [placeFilter, setPlaceFilter] = useState<string>('ALL');

  const visible = useMemo(() => {
    const byKind = kindFilter === 'ALL' ? PROCESSING_ARCHIVE : entriesByKind(kindFilter);
    if (placeFilter === 'ALL') return byKind;
    return byKind.filter((entry) => entry.id === placeFilter);
  }, [kindFilter, placeFilter]);

  const programVisible = useMemo(() => visible.filter((entry) => entry.kind === 'PROGRAM'), [visible]);
  const exploratoryVisible = useMemo(
    () => visible.filter((entry) => entry.kind === 'EXPLORATORY'),
    [visible],
  );
  const withoutMarkers = useMemo(() => entriesWithoutMarkers(visible), [visible]);

  return (
    <section className="home-section archive-section" aria-label="Processing archive">
      <div className="archive-page-heading-copy">
        <p className="section-eyebrow">PUBLIC ARCHIVE</p>
        <h2>Processing archive</h2>
        <p>
          Every Find Displacements run screened for a landslide or glacier-collapse event. SARGuardian flags
          candidates for human review — it does not predict collapses, and the flagging thresholds are not
          calibrated. Rates are window-average rates from the runs’ Stage 2 records, not instant speeds and not
          forecasts. Where data was collected before the collapse, the flagged areas were visible in that data;
          nothing here says anyone was warned.
        </p>
      </div>

      <div className="archive-filters" role="group" aria-label="Filter the processing archive">
        <button
          type="button"
          className={kindFilter === 'ALL' ? 'section-action' : 'section-action secondary'}
          aria-pressed={kindFilter === 'ALL'}
          onClick={() => setKindFilter('ALL')}
        >
          All runs
        </button>
        <button
          type="button"
          className={kindFilter === 'PROGRAM' ? 'section-action' : 'section-action secondary'}
          aria-pressed={kindFilter === 'PROGRAM'}
          onClick={() => setKindFilter('PROGRAM')}
        >
          Program
        </button>
        <button
          type="button"
          className={kindFilter === 'EXPLORATORY' ? 'section-action' : 'section-action secondary'}
          aria-pressed={kindFilter === 'EXPLORATORY'}
          onClick={() => setKindFilter('EXPLORATORY')}
        >
          Exploratory
        </button>
        <label htmlFor="processing-archive-place">
          Place:
          <select
            id="processing-archive-place"
            value={placeFilter}
            onChange={(event) => setPlaceFilter(event.target.value)}
          >
            <option value="ALL">All places</option>
            {PROCESSING_ARCHIVE.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.place} — {entry.runLabel}
              </option>
            ))}
          </select>
        </label>
      </div>

      <ProcessingArchiveMap entries={visible} />

      {programVisible.length > 0 && (
        <>
          <h3>Program runs</h3>
          <div className="archive-list">
            {programVisible.map((entry) => (
              <ArchiveEntryCard key={entry.id} entry={entry} />
            ))}
          </div>
        </>
      )}
      {exploratoryVisible.length > 0 && (
        <>
          <h3>Exploratory runs — not program evidence</h3>
          <div className="archive-list">
            {exploratoryVisible.map((entry) => (
              <ArchiveEntryCard key={entry.id} entry={entry} />
            ))}
          </div>
        </>
      )}
      {visible.length === 0 && (
        <p className="section-status" role="status">
          No runs match this filter.
        </p>
      )}
      {withoutMarkers.length > 0 && (
        <p className="section-status">
          {withoutMarkers.map((entry) => entry.place).join(', ')}: no collapse marker is placed — see each
          entry for the reason.
        </p>
      )}
    </section>
  );
}
