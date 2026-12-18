import type { PlaceSummary } from '@/api/types';
import { CrowdPill } from '@/components/CrowdPill';
import { clockTime } from '@/lib/time';

interface Props {
  place: PlaceSummary;
  selected: boolean;
  forecastMode?: boolean;
  onSelect: (id: number) => void;
  pinned?: boolean;
  comparisonFull?: boolean;
  onToggleComparison?: (id: number) => void;
}

export const PLACE_COLUMNS = 'grid grid-cols-[minmax(0,1.6fr)_minmax(4rem,1fr)_minmax(4rem,1fr)] items-center gap-1.5 px-2.5';

export function PlaceCard({
  place, selected, forecastMode = false, onSelect, pinned = false, comparisonFull, onToggleComparison,
}: Props) {
  const unavailable = place.freshness.status === 'unavailable';
  const observed = place.freshness.observed_at;
  const observedLabel = unavailable ? (observed ? '관측 갱신 대기' : '수집 대기')
    : `${clockTime(observed)} 관측${place.freshness.status === 'stale' ? ' · 지연' : ''}`;
  const highlighted = 'rounded-lg bg-surface-sunken px-0.5 py-1';
  const quieter = !unavailable && place.baseline?.relative === 'quieter';

  return (
    <li className="flex items-stretch border-t border-line">
      <button type="button" onClick={() => onSelect(place.id)} aria-pressed={selected}
        className={`${PLACE_COLUMNS} min-h-16 min-w-0 flex-1 py-1.5 text-left transition-colors hover:bg-surface-sunken/60 ${selected ? 'bg-surface-sunken' : ''}`}>
        <span className="min-w-0">
          <span className="block wrap-anywhere text-sm leading-tight font-semibold">{place.name}</span>
          <span className="mt-1 block text-xs text-ink-muted tabular-nums">{observedLabel}</span>
        </span>
        <span className={`text-center ${forecastMode ? '' : highlighted}`}>
          <CrowdPill level={unavailable ? null : place.crowd.level} size="sm" showIcon={false} />
          {quieter && <span className="mt-0.5 block text-[11px] leading-tight font-medium text-accent">평소보다 한산</span>}
        </span>
        <span className={`text-center ${forecastMode ? highlighted : ''}`}>
          {place.forecast ? <CrowdPill level={place.forecast.level} size="sm" showIcon={false} />
            : <span className="text-xs text-ink-muted">예상 없음</span>}
        </span>
      </button>
      {onToggleComparison && (
        <button
          type="button"
          aria-label={`${place.name} 비교 ${pinned ? '해제' : '고정'}`}
          aria-pressed={pinned}
          disabled={comparisonFull && !pinned}
          onClick={() => onToggleComparison(place.id)}
          className="w-11 shrink-0 text-xs font-medium text-ink-muted hover:bg-surface-sunken aria-pressed:text-accent disabled:opacity-40"
        >
          {pinned ? '해제' : '＋ 고정'}
        </button>
      )}
    </li>
  );
}
