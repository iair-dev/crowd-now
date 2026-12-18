import { useMemo } from 'react';
import type { PlaceSummary } from '@/api/types';
import { markerCrowd } from '@/lib/crowd';

interface Props {
  places: PlaceSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  /** 지도를 쓰지 못하는 이유. 화면 안내 문구만 달라진다 */
  reason?: 'no-key' | 'load-failed';
  forecast?: boolean;
  bottomInset?: number;
  comparisonIds?: number[];
  resultCount?: number;
}

const PADDING = 0.02;

/**
 * 지도 SDK 키가 없을 때 쓰는 좌표 플롯.
 * 실제 지도는 아니지만 장소의 공간 분포와 혼잡도 분포를 함께 볼 수 있다.
 */
export function PlotMap({
  places, selectedId, onSelect, reason = 'no-key', forecast = false, bottomInset = 0,
  comparisonIds = [], resultCount = places.length,
}: Props) {
  const bounds = useMemo(() => {
    if (places.length === 0) return { minLat: 37.42, maxLat: 37.7, minLng: 126.76, maxLng: 127.18 };
    const lats = places.map((p) => p.lat);
    const lngs = places.map((p) => p.lng);
    return {
      minLat: Math.min(...lats) - PADDING,
      maxLat: Math.max(...lats) + PADDING,
      minLng: Math.min(...lngs) - PADDING,
      maxLng: Math.max(...lngs) + PADDING,
    };
  }, [places]);

  const position = (place: PlaceSummary) => ({
    x: ((place.lng - bounds.minLng) / (bounds.maxLng - bounds.minLng)) * 100,
    y: (1 - (place.lat - bounds.minLat) / (bounds.maxLat - bounds.minLat)) * 100,
  });

  return (
    <div className="relative h-full w-full overflow-hidden bg-surface-sunken">
      <div
        className="absolute inset-0 opacity-40"
        style={{
          backgroundImage:
            'linear-gradient(var(--color-line) 1px, transparent 1px), linear-gradient(90deg, var(--color-line) 1px, transparent 1px)',
          backgroundSize: '48px 48px',
        }}
        aria-hidden="true"
      />
      <p className="absolute left-3 top-3 z-10 rounded-md bg-surface-raised/90 px-2 py-1 text-xs text-ink-muted">
        {reason === 'load-failed'
          ? '지도를 불러오지 못해 좌표 분포로 표시합니다'
          : '지도 키가 없어 좌표 분포로 표시합니다'}
        {places.length > resultCount && <span className="block">검색 {resultCount}곳 · 지도 {places.length}곳</span>}
      </p>
      <ul className="absolute inset-x-0 top-8 m-0 list-none p-0" style={{ bottom: bottomInset + 36 }}>
        {places.map((place) => {
          const { x, y } = position(place);
          const token = markerCrowd(place, forecast);
          const selected = place.id === selectedId;
          const pinned = comparisonIds.includes(place.id);
          const dimmed = !forecast && place.freshness.status === 'unavailable';
          return (
            <li
              key={place.id}
              className="absolute"
              style={{ left: `${x}%`, top: `${y}%`, transform: 'translate(-50%, -50%)' }}
            >
              <button
                type="button"
                onClick={() => onSelect(place.id)}
                aria-label={`지도 표시: ${place.name} ${token.label}${pinned ? ' · 비교 고정' : ''}`}
                aria-pressed={selected}
                className={`flex items-center justify-center rounded-full border-2 transition-transform ${
                  selected ? 'h-6 w-6 border-accent' : 'h-4 w-4 border-surface-raised'
                } ${pinned ? 'outline-2 outline-offset-1 outline-accent' : ''} ${dimmed ? 'opacity-40' : ''} hover:scale-125`}
                style={{ backgroundColor: token.color }}
                title={`${place.name} · ${token.label}`}
              />
            </li>
          );
        })}
      </ul>
    </div>
  );
}
