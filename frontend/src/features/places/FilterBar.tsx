import { useState } from 'react';
import type { PlaceFilters } from '@/api/queries';
import type { SortOption } from '@/api/types';
import { CATEGORIES, CROWD_LEVELS, crowdToken } from '@/lib/crowd';
import { toggle } from '@/lib/url-state';

interface Props {
  filters: PlaceFilters;
  onChange: (filters: PlaceFilters) => void;
  timeLabel: string;
}

const SORT_LABELS: Record<SortOption, string> = {
  least_crowded: '덜 붐비는 순',
  most_crowded: '붐비는 순',
  name: '이름순',
};

export function FilterBar({ filters, onChange, timeLabel }: Props) {
  const [expanded, setExpanded] = useState(false);
  const count = filters.categories.length + filters.levels.length + Number(filters.sort !== 'least_crowded');
  const chip = (active: boolean) =>
    `rounded-full border px-3 py-1.5 text-sm transition-colors ${
      active ? 'border-accent bg-accent/10 text-accent' : 'border-line text-ink-muted hover:border-accent/50'
    }`;

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor="place-search">
          장소 검색
        </label>
        <input
          id="place-search"
          type="search"
          value={filters.q}
          onChange={(event) => onChange({ ...filters, q: event.target.value })}
          placeholder="장소 검색"
          className="min-h-11 min-w-0 flex-1 rounded-lg border border-line bg-surface-raised px-3 py-2 text-base md:text-sm"
        />
        <button type="button" className="min-h-11 rounded-lg border border-line bg-surface-raised px-3 text-sm"
          aria-controls="place-filters" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
          필터{count > 0 ? ` ${count}` : ''}
        </button>
      </div>
      <div id="place-filters" className="space-y-2 pb-1" hidden={!expanded}>
        <label className="sr-only" htmlFor="place-sort">
          정렬
        </label>
        <select
          id="place-sort"
          value={filters.sort}
          onChange={(event) => onChange({ ...filters, sort: event.target.value as SortOption })}
          className="rounded-lg border border-line bg-surface-raised px-3 py-2 text-sm"
        >
          {Object.entries(SORT_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>

        <div className="flex flex-wrap gap-2" role="group" aria-label="카테고리 필터">
          {CATEGORIES.map((category) => (
            <button
              key={category.value}
              type="button"
              aria-pressed={filters.categories.includes(category.value)}
              onClick={() => onChange({ ...filters, categories: toggle(filters.categories, category.value) })}
              className={chip(filters.categories.includes(category.value))}
            >
              {category.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="혼잡도 필터">
          <span className="w-full text-xs text-ink-muted">혼잡도 · {timeLabel}</span>
          {CROWD_LEVELS.map((level) => {
            const token = crowdToken(level);
            const active = filters.levels.includes(level);
            return (
              <button
                key={level}
                type="button"
                aria-pressed={active}
                onClick={() => onChange({ ...filters, levels: toggle(filters.levels, level) })}
                className={chip(active)}
              >
                <span aria-hidden="true" style={{ color: token.color }}>
                  {token.icon}
                </span>{' '}
                {token.label}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
