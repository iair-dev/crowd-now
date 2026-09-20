import { describe, expect, it } from 'vitest';
import { DEFAULT_FILTERS, hasActiveFilters, parseFilters, toggle, writeFilters } from '@/lib/url-state';

const parse = (search: string) => parseFilters(new URLSearchParams(search));

describe('URL 상태 해석', () => {
  it('빈 주소는 기본값을 준다', () => {
    expect(parse('')).toEqual(DEFAULT_FILTERS);
  });

  it('카테고리와 혼잡도를 목록으로 읽는다', () => {
    const filters = parse('category=park,heritage&level=1,2');
    expect(filters.categories).toEqual(['park', 'heritage']);
    expect(filters.levels).toEqual([1, 2]);
  });

  it('범위를 벗어난 혼잡도는 버린다', () => {
    expect(parse('level=0,2,9').levels).toEqual([2]);
  });

  it('모르는 정렬값은 기본값으로 되돌린다', () => {
    expect(parse('sort=nope').sort).toBe('least_crowded');
    expect(parse('sort=name').sort).toBe('name');
  });
});

describe('URL 상태 기록', () => {
  it('기본값은 주소에 남기지 않는다', () => {
    const params = writeFilters(new URLSearchParams(), DEFAULT_FILTERS);
    expect(params.toString()).toBe('');
  });

  it('선택한 값만 기록한다', () => {
    const params = writeFilters(new URLSearchParams(), {
      categories: ['park'],
      levels: [1, 2],
      sort: 'name',
      q: '한강',
    });
    expect(params.get('category')).toBe('park');
    expect(params.get('level')).toBe('1,2');
    expect(params.get('sort')).toBe('name');
    expect(params.get('q')).toBe('한강');
  });

  it('기존 파라미터는 보존한다', () => {
    const params = writeFilters(new URLSearchParams('view=map'), DEFAULT_FILTERS);
    expect(params.get('view')).toBe('map');
  });

  it('왕복해도 같은 값이 나온다', () => {
    const filters = { categories: ['park'], levels: [3], sort: 'most_crowded' as const, q: '공원' };
    expect(parseFilters(writeFilters(new URLSearchParams(), filters))).toEqual(filters);
  });
});

describe('보조 함수', () => {
  it('토글은 값을 넣고 뺀다', () => {
    expect(toggle(['a'], 'b')).toEqual(['a', 'b']);
    expect(toggle(['a', 'b'], 'a')).toEqual(['b']);
  });

  it('활성 필터 여부를 판단한다', () => {
    expect(hasActiveFilters(DEFAULT_FILTERS)).toBe(false);
    expect(hasActiveFilters({ ...DEFAULT_FILTERS, levels: [1] })).toBe(true);
  });
});
