import type { PlaceSummary } from '@/api/types';
import { CrowdPill } from '@/components/CrowdPill';
import { FreshnessBadge } from '@/components/FreshnessBadge';
import { categoryLabel, formatPopulation } from '@/lib/crowd';

interface Props {
  place: PlaceSummary;
  selected: boolean;
  onSelect: (id: number) => void;
}

export function PlaceCard({ place, selected, onSelect }: Props) {
  const population = formatPopulation(place.crowd.ppltn_min, place.crowd.ppltn_max);
  const waiting = place.freshness.status === 'unavailable';
  const facts: string[] = [];
  if (place.summary.sensible_temp != null) facts.push(`체감 ${Math.round(place.summary.sensible_temp)}°`);
  else if (place.summary.temp != null) facts.push(`${Math.round(place.summary.temp)}°`);
  if (place.summary.pm10_level) facts.push(`미세먼지 ${place.summary.pm10_level}`);
  if (place.summary.parking_free != null) facts.push(`주차 ${place.summary.parking_free}면`);

  return (
    <li>
      <button
        type="button"
        onClick={() => onSelect(place.id)}
        aria-pressed={selected}
        className={`w-full rounded-xl border p-4 text-left transition-colors ${
          selected ? 'border-accent bg-surface-raised' : 'border-line bg-surface-raised hover:border-accent/50'
        } ${waiting ? 'opacity-60' : ''}`}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="truncate font-semibold">{place.name}</p>
            <p className="mt-0.5 text-xs text-ink-muted">{categoryLabel(place.category)}</p>
          </div>
          <CrowdPill level={waiting ? null : place.crowd.level} size="sm" />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-muted">
          {population && !waiting && <span>{population}</span>}
          {facts.map((fact) => (
            <span key={fact}>{fact}</span>
          ))}
          {place.summary.event_count > 0 && (
            <span className="rounded-full bg-accent/10 px-2 py-0.5 text-xs text-accent">
              행사 {place.summary.event_count}
            </span>
          )}
        </div>
        <div className="mt-2">
          <FreshnessBadge freshness={place.freshness} />
        </div>
      </button>
    </li>
  );
}
