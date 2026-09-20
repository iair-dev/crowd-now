import { useEffect, useRef } from 'react';
import type { PlaceSummary } from '@/api/types';
import { crowdToken } from '@/lib/crowd';
import type { KakaoMap, KakaoOverlay } from './useKakaoLoader';

interface Props {
  places: PlaceSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  center: { lat: number; lng: number };
  zoom: number;
}

function markerElement(place: PlaceSummary, selected: boolean): HTMLElement {
  const token = crowdToken(place.crowd.level);
  const button = document.createElement('button');
  button.type = 'button';
  button.title = `${place.name} · ${token.label}`;
  button.setAttribute('aria-label', `지도 표시: ${place.name} ${token.label}`);
  const size = selected ? 26 : 18;
  button.style.cssText = [
    `width:${size}px`,
    `height:${size}px`,
    'border-radius:9999px',
    `background:${token.color}`,
    `border:2px solid ${selected ? 'var(--color-accent)' : 'var(--color-surface-raised)'}`,
    'cursor:pointer',
    'padding:0',
    'box-shadow:0 1px 4px rgba(0,0,0,0.25)',
    place.freshness.status === 'unavailable' ? 'opacity:0.45' : '',
  ].join(';');
  return button;
}

/** Kakao 지도 구현. 지도 SDK 의존은 이 파일 안에만 둔다. */
export function KakaoMapView({ places, selectedId, onSelect, center, zoom }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<KakaoMap | null>(null);
  const overlays = useRef<Map<number, KakaoOverlay>>(new Map());

  useEffect(() => {
    if (!container.current || !window.kakao?.maps || map.current) return;
    map.current = new window.kakao.maps.Map(container.current, {
      center: new window.kakao.maps.LatLng(center.lat, center.lng),
      level: zoom,
    });
  }, [center.lat, center.lng, zoom]);

  useEffect(() => {
    const maps = window.kakao?.maps;
    if (!maps || !map.current) return;
    const current = overlays.current;
    const seen = new Set<number>();
    for (const place of places) {
      seen.add(place.id);
      current.get(place.id)?.setMap(null);
      const element = markerElement(place, place.id === selectedId);
      element.addEventListener('click', () => onSelect(place.id));
      const overlay = new maps.CustomOverlay({
        position: new maps.LatLng(place.lat, place.lng),
        content: element,
        zIndex: place.id === selectedId ? 10 : 1,
      });
      overlay.setMap(map.current);
      current.set(place.id, overlay);
    }
    for (const [id, overlay] of current) {
      if (!seen.has(id)) {
        overlay.setMap(null);
        current.delete(id);
      }
    }
  }, [places, selectedId, onSelect]);

  useEffect(() => {
    const maps = window.kakao?.maps;
    if (!maps || !map.current || selectedId == null) return;
    const place = places.find((item) => item.id === selectedId);
    if (place) map.current.panTo(new maps.LatLng(place.lat, place.lng));
  }, [selectedId, places]);

  useEffect(() => {
    const overlaysRef = overlays.current;
    return () => {
      for (const overlay of overlaysRef.values()) overlay.setMap(null);
      overlaysRef.clear();
    };
  }, []);

  return <div ref={container} className="h-full w-full" />;
}
