/** 화면 상태를 URL 검색 파라미터에 보관한다. 새로고침과 공유 링크에서 그대로 복원된다. */
import type { PlaceFilters } from '@/api/queries';
import type { SortOption } from '@/api/types';

const SORTS: SortOption[] = ['least_crowded', 'most_crowded', 'name'];
export const COMPARISON_LIMIT = 3;
export const DEFAULT_FILTERS: PlaceFilters = {
  categories: [],
  levels: [],
  sort: 'least_crowded',
  q: '',
};

function list(value: string | null): string[] {
  return (value ?? '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}

export function parseComparison(params: URLSearchParams): number[] {
  const ids = list(params.get('compare')).filter((id) => /^[0-9]+$/.test(id)).map(Number);
  return [...new Set(ids.filter((id) => id > 0 && id <= 2_147_483_647))].slice(0, COMPARISON_LIMIT);
}

export function parseFilters(params: URLSearchParams): PlaceFilters {
  const sort = params.get('sort');
  return {
    categories: list(params.get('category')),
    levels: list(params.get('level'))
      .map(Number)
      .filter((value) => value >= 1 && value <= 4),
    sort: SORTS.includes(sort as SortOption) ? (sort as SortOption) : DEFAULT_FILTERS.sort,
    q: params.get('q')?.slice(0, 60) ?? '',
  };
}

/** 기본값은 URL에 쓰지 않는다. 주소가 짧아지고 공유 링크가 읽기 쉬워진다. */
export function writeFilters(params: URLSearchParams, filters: PlaceFilters): URLSearchParams {
  const next = new URLSearchParams(params);
  const apply = (key: string, value: string) => {
    if (value) next.set(key, value);
    else next.delete(key);
  };
  apply('category', filters.categories.join(','));
  apply('level', filters.levels.join(','));
  apply('sort', filters.sort === DEFAULT_FILTERS.sort ? '' : filters.sort);
  apply('q', filters.q.trim());
  return next;
}

export function toggle<T>(values: T[], value: T): T[] {
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
}

export function hasActiveFilters(filters: PlaceFilters): boolean {
  return (
    filters.categories.length > 0 ||
    filters.levels.length > 0 ||
    filters.q.trim().length > 0 ||
    filters.sort !== DEFAULT_FILTERS.sort
  );
}
