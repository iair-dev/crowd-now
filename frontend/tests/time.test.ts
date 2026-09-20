import { describe, expect, it } from 'vitest';
import { clockTime, hourLabel, minutesAgo, relativeTime } from '@/lib/time';

const now = new Date('2026-09-21T15:00:00+09:00');

describe('상대 시간', () => {
  it('1분 미만은 방금으로 표시한다', () => {
    expect(relativeTime('2026-09-21T14:59:40+09:00', now)).toBe('방금');
  });

  it('분, 시간, 일 단위로 바꾼다', () => {
    expect(relativeTime('2026-09-21T14:45:00+09:00', now)).toBe('15분 전');
    expect(relativeTime('2026-09-21T12:00:00+09:00', now)).toBe('3시간 전');
    expect(relativeTime('2026-09-19T15:00:00+09:00', now)).toBe('2일 전');
  });

  it('값이 없으면 수집 대기로 표시한다', () => {
    expect(relativeTime(null, now)).toBe('수집 대기');
    expect(relativeTime('이상한 값', now)).toBe('수집 대기');
  });

  it('미래 시각은 음수로 만들지 않는다', () => {
    expect(minutesAgo('2026-09-21T15:30:00+09:00', now)).toBe(0);
  });
});

describe('시각 표시', () => {
  it('24시간제로 보여준다', () => {
    expect(clockTime('2026-09-21T14:05:00+09:00')).toBe('14:05');
  });

  it('값이 없으면 빈 문자열을 준다', () => {
    expect(clockTime(null)).toBe('');
  });
});

describe('시간대', () => {
  it('기기 시간대와 무관하게 한국 시간으로 보여준다', () => {
    // 이 테스트는 UTC 컨테이너에서도 14:05가 나와야 한다.
    expect(clockTime('2026-09-21T14:05:00+09:00')).toBe('14:05');
    expect(hourLabel('2026-09-21T14:05:00+09:00')).toBe('14시');
  });
});
