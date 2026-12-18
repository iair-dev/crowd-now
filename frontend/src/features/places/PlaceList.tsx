import type { PlaceSummary } from '@/api/types';
import { CardSkeleton } from '@/components/Skeleton';
import { EmptyState } from '@/components/EmptyState';
import { PLACE_COLUMNS, PlaceCard } from './PlaceCard';

interface Props {
  places: PlaceSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  loading: boolean;
  onReset: () => void;
  forecastLabel: string;
  forecastMode: boolean;
}

export function PlaceList({ places, selectedId, onSelect, loading, onReset, forecastLabel, forecastMode }: Props) {
  if (loading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }, (_, index) => (
          <CardSkeleton key={index} />
        ))}
      </div>
    );
  }
  if (places.length === 0) {
    return (
      <EmptyState
        title="조건에 맞는 장소가 없습니다"
        description="필터를 줄이면 더 많은 장소를 볼 수 있어요."
        action={
          <button
            type="button"
            onClick={onReset}
            className="rounded-lg border border-line px-3 py-2 text-sm hover:border-accent"
          >
            필터 초기화
          </button>
        }
      />
    );
  }
  return (
    <div className="rounded-xl border border-line bg-surface-raised">
      <div className={`${PLACE_COLUMNS} py-2 text-xs text-ink-muted`}>
        <span>{places.length}곳</span>
        <span className={`text-center ${forecastMode ? '' : 'font-semibold text-accent'}`}>관측</span>
        <span className={`text-center ${forecastMode ? 'font-semibold text-accent' : ''}`}>{forecastLabel}</span>
      </div>
      <ul aria-label="장소 목록">
        {places.map((place) => (
          <PlaceCard
            key={place.id}
            place={place}
            selected={place.id === selectedId}
            onSelect={onSelect}
            forecastMode={forecastMode}
          />
        ))}
      </ul>
    </div>
  );
}
