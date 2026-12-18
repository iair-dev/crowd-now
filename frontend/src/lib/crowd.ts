import type { PlaceSummary } from '@/api/types';

/** 혼잡도 4단계의 표시 규칙. 색·라벨·아이콘을 한 곳에서 정의한다. */

export type CrowdLevel = 1 | 2 | 3 | 4;

export interface CrowdToken {
  level: CrowdLevel;
  label: string;
  short: string;
  icon: string;
  /** 마커·점 등 채움색으로 쓰는 CSS 변수. 글자에는 text 토큰을 쓴다 */
  color: string;
  bg: string;
  text: string;
  description: string;
}

const TOKENS: Record<CrowdLevel, CrowdToken> = {
  1: {
    level: 1,
    label: '여유',
    short: '여유',
    icon: '○',
    color: 'var(--color-crowd-1)',
    bg: 'bg-crowd-1/15',
    text: 'text-crowd-1-ink',
    description: '여유롭게 이동할 수 있어요',
  },
  2: {
    level: 2,
    label: '보통',
    short: '보통',
    icon: '◔',
    color: 'var(--color-crowd-2)',
    bg: 'bg-crowd-2/20',
    text: 'text-crowd-2-ink',
    description: '사람이 있지만 불편하지 않아요',
  },
  3: {
    level: 3,
    label: '약간 붐빔',
    short: '약간',
    icon: '◑',
    color: 'var(--color-crowd-3)',
    bg: 'bg-crowd-3/20',
    text: 'text-crowd-3-ink',
    description: '이동할 때 다소 불편할 수 있어요',
  },
  4: {
    level: 4,
    label: '붐빔',
    short: '붐빔',
    icon: '●',
    color: 'var(--color-crowd-4)',
    bg: 'bg-crowd-4/20',
    text: 'text-crowd-4-ink',
    description: '사람이 많아 이동이 어려워요',
  },
};

export const CROWD_LEVELS: CrowdLevel[] = [1, 2, 3, 4];

export const UNKNOWN_CROWD: CrowdToken = {
  level: 1,
  label: '정보 없음',
  short: '없음',
  icon: '–',
  color: 'var(--color-crowd-none)',
  bg: 'bg-crowd-none/15',
  text: 'text-ink-muted',
  description: '아직 수집되지 않았어요',
};

export function crowdToken(level: number | null | undefined): CrowdToken {
  if (level === 1 || level === 2 || level === 3 || level === 4) return TOKENS[level];
  return UNKNOWN_CROWD;
}

export function markerCrowd(place: PlaceSummary, forecast: boolean) {
  if (forecast) {
    return place.forecast ? crowdToken(place.forecast.level) : { ...UNKNOWN_CROWD, label: '예상 없음' };
  }
  return crowdToken(place.freshness.status === 'unavailable' ? null : place.crowd.level);
}

export const CATEGORIES: { value: string; label: string }[] = [
  { value: 'tourist_zone', label: '관광특구' },
  { value: 'commercial', label: '발달상권' },
  { value: 'dense_area', label: '인구밀집' },
  { value: 'park', label: '공원' },
  { value: 'heritage', label: '고궁·문화유산' },
];

export function categoryLabel(value: string): string {
  return CATEGORIES.find((item) => item.value === value)?.label ?? value;
}

/** 인구 범위를 "약 2.4만~2.6만 명"처럼 읽기 쉽게 만든다. 출처가 추정 범위를 준다. */
export function formatPopulation(min?: number | null, max?: number | null): string | null {
  if (min == null && max == null) return null;
  const unit = (value: number) =>
    value >= 10000 ? `${(value / 10000).toFixed(1).replace(/\.0$/, '')}만` : value.toLocaleString('ko-KR');
  if (min != null && max != null && min !== max) return `약 ${unit(min)}~${unit(max)}명`;
  return `약 ${unit((min ?? max) as number)}명`;
}
