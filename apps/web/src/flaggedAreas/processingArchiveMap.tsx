/**
 * Collapse-marker map for the processing archive. Reuses the shared
 * Google Maps loader and the KnownPlaceGoogleMap marker pattern (one
 * shared InfoWindow, per-marker circle icon, listeners removed on
 * cleanup). Markers come only from processingArchive.ts — never invented
 * here. Places without a marker are listed below the map with the
 * reason, never given a fake marker.
 */
import { useEffect, useMemo, useRef, useState } from 'react';
import { importLibrary } from '@googlemaps/js-api-loader';
import { configureGoogleMaps } from '../googleMapsLoader';
import {
  collapseMarkerInfoWindowHtml,
  collapseMarkerStyle,
  entriesWithMarkers,
  markerVisualKind,
  type ProcessingArchiveEntry,
} from './processingArchive';

export function ProcessingArchiveMap({ entries }: { entries: ProcessingArchiveEntry[] }) {
  const mapElementRef = useRef<HTMLDivElement | null>(null);
  const [mapError, setMapError] = useState('');
  const marked = useMemo(() => entriesWithMarkers(entries), [entries]);

  useEffect(() => {
    if (marked.length === 0) return undefined;
    let active = true;
    const apiKey = (import.meta.env.VITE_GOOGLE_MAPS_API_KEY as string | undefined)?.trim();
    if (!apiKey) {
      setMapError(
        'Google Maps is not configured in this build, so the marker map cannot load. The entries below still list every collapse marker and its source.',
      );
      return () => {
        active = false;
      };
    }
    try {
      configureGoogleMaps(apiKey);
    } catch {
      setMapError('Google Maps was already initialised with a different API key, so the marker map cannot load here.');
      return () => {
        active = false;
      };
    }
    if (!mapElementRef.current) {
      return () => {
        active = false;
      };
    }
    let info: google.maps.InfoWindow | null = null;
    const markers: google.maps.Marker[] = [];
    const listeners: google.maps.MapsEventListener[] = [];
    void importLibrary('maps')
      .then((library) => {
        if (!active || !mapElementRef.current) return;
        const maps = library as google.maps.MapsLibrary;
        const instance = new maps.Map(mapElementRef.current, {
          center: { lat: 20, lng: 0 },
          zoom: 2,
          mapTypeId: 'terrain',
          mapTypeControl: true,
          fullscreenControl: true,
          streetViewControl: false,
          clickableIcons: false,
        });
        info = new google.maps.InfoWindow();
        const bounds = new google.maps.LatLngBounds();
        for (const entry of marked) {
          if (!entry.marker) continue;
          const style = collapseMarkerStyle(markerVisualKind(entry));
          if (!style) continue;
          const marker = new google.maps.Marker({
            map: instance,
            position: { lat: entry.marker.lat, lng: entry.marker.lng },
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
              text: entry.runLabel,
              color: style.fillColor,
              fontSize: '11px',
              fontWeight: '700',
            },
            title: `${entry.place} — ${entry.runLabel}`,
            optimized: true,
          });
          markers.push(marker);
          bounds.extend(marker.getPosition() as google.maps.LatLng);
          const popup = info as google.maps.InfoWindow;
          listeners.push(
            marker.addListener('click', () => {
              popup.setContent(collapseMarkerInfoWindowHtml(entry));
              popup.open({ map: instance, anchor: marker });
            }),
          );
        }
        if (!bounds.isEmpty()) instance.fitBounds(bounds, 64);
        setMapError('');
      })
      .catch(() => {
        if (active) {
          setMapError('Google Maps could not load. Check the API-key restrictions and allowed website referrers, then reload.');
        }
      });
    return () => {
      active = false;
      info?.close();
      listeners.forEach((listener) => listener.remove());
      markers.forEach((marker) => marker.setMap(null));
    };
  }, [marked]);

  if (marked.length === 0) {
    return (
      <p className="section-status" role="status">
        No collapse markers in this selection — the listed entries explain why.
      </p>
    );
  }

  return (
    <div className="processing-archive-map-shell">
      <div
        className="processing-archive-map"
        ref={mapElementRef}
        role="application"
        aria-label="Map of collapse markers for the listed processing runs"
        style={{ height: '420px', width: '100%' }}
      />
      {mapError && (
        <div className="section-status" role="alert">
          {mapError}
        </div>
      )}
      <div className="section-status" aria-label="Map legend">
        <span>
          <span
            style={{
              display: 'inline-block',
              width: 10,
              height: 10,
              borderRadius: '50%',
              backgroundColor: '#15803d',
            }}
          />{' '}
          Confirmed collapse point
        </span>{' '}
        <span>
          <span
            style={{
              display: 'inline-block',
              width: 10,
              height: 10,
              borderRadius: '50%',
              backgroundColor: '#b45309',
            }}
          />{' '}
          Approximate collapse area
        </span>{' '}
        <span>
          <span
            style={{
              display: 'inline-block',
              width: 10,
              height: 10,
              borderRadius: '50%',
              backgroundColor: '#0284c7',
            }}
          />{' '}
          Lake only — no collapse marker
        </span>
      </div>
      <p className="section-status">
        Markers show where the collapse happened, not what the screen flagged. A marker is only placed where a
        verified point exists; places without one are listed below with the reason. Click a marker for its source
        and the run link.
      </p>
    </div>
  );
}
