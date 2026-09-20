import { describe, expect, it } from 'vitest';
import { CROWD_LEVELS, categoryLabel, crowdToken, formatPopulation } from '@/lib/crowd';

describe('혼잡도 토큰', () => {
  it('4단계마다 라벨과 아이콘을 함께 제공한다', () => {
    for (const level of CROWD_LEVELS) {
      const token = crowdToken(level);
      expect(token.label).not.toHaveLength(0);
      expect(token.icon).not.toHaveLength(0);
      expect(token.color).toContain('--color-crowd-');
    }
  });

  it('단계별 라벨이 서로 다르다', () => {
    const labels = CROWD_LEVELS.map((level) => crowdToken(level).label);
    expect(new Set(labels).size).toBe(CROWD_LEVELS.length);
  });

  it('값이 없으면 정보 없음으로 처리한다', () => {
    expect(crowdToken(null).label).toBe('정보 없음');
    expect(crowdToken(undefined).label).toBe('정보 없음');
    expect(crowdToken(9).label).toBe('정보 없음');
  });
});

describe('카테고리 라벨', () => {
  it('알려진 값은 한국어로 바꾼다', () => {
    expect(categoryLabel('tourist_zone')).toBe('관광특구');
  });

  it('모르는 값은 그대로 둔다', () => {
    expect(categoryLabel('unknown_zone')).toBe('unknown_zone');
  });
});

describe('인구 표시', () => {
  it('범위를 만 단위로 줄여 보여준다', () => {
    expect(formatPopulation(24000, 26000)).toBe('약 2.4만~2.6만명');
  });

  it('만 미만은 천 단위 구분자를 쓴다', () => {
    expect(formatPopulation(3000, 3500)).toBe('약 3,000~3,500명');
  });

  it('값이 하나면 범위로 쓰지 않는다', () => {
    expect(formatPopulation(5000, 5000)).toBe('약 5,000명');
    expect(formatPopulation(null, 5000)).toBe('약 5,000명');
  });

  it('값이 없으면 null을 준다', () => {
    expect(formatPopulation(null, null)).toBeNull();
  });
});
