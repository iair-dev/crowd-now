/** 시간 표시. 서버는 KST ISO 8601로 내려준다.
 *
 * 서울 기준 서비스이므로 시각은 항상 한국 시간으로 보여준다. 기기 시간대를 따르면
 * 다른 시간대에서 열었을 때 관측 시각이 실제와 어긋나 보인다.
 * 경과 시간(relativeTime)은 차이 계산이라 시간대와 무관하다.
 */
const SEOUL = 'Asia/Seoul';

export function minutesAgo(iso?: string | null, now: Date = new Date()): number | null {
  if (!iso) return null;
  const value = new Date(iso);
  if (Number.isNaN(value.getTime())) return null;
  return Math.max(0, Math.round((now.getTime() - value.getTime()) / 60000));
}

export function relativeTime(iso?: string | null, now: Date = new Date()): string {
  const minutes = minutesAgo(iso, now);
  if (minutes == null) return '수집 대기';
  if (minutes < 1) return '방금';
  if (minutes < 60) return `${minutes}분 전`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}시간 전`;
  return `${Math.floor(hours / 24)}일 전`;
}

export function clockTime(iso?: string | null): string {
  if (!iso) return '';
  const value = new Date(iso);
  if (Number.isNaN(value.getTime())) return '';
  return value.toLocaleTimeString('ko-KR', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone: SEOUL,
  });
}

export function hourLabel(iso?: string | null): string {
  if (!iso) return '';
  const value = new Date(iso);
  if (Number.isNaN(value.getTime())) return '';
  const hour = value.toLocaleString('ko-KR', { hour: 'numeric', hourCycle: 'h23', timeZone: SEOUL });
  return hour.replace(/[^0-9]/g, '') + '시';
}

export function seoulDate(value: Date | string): string {
  return new Date(value).toLocaleDateString('sv-SE', { timeZone: SEOUL });
}

export function forecastTime(iso: string, now = new Date()): string {
  return (seoulDate(iso) > seoulDate(now) ? '내일 ' : '') + hourLabel(iso);
}

export function parseForecastTime(value: string | null, now: Date): string | null {
  if (!value || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$/.test(value)) {
    return null;
  }
  const instant = Date.parse(value);
  if (!(instant > now.getTime() && instant <= now.getTime() + 12 * 3_600_000)) return null;
  return new Date(instant).toISOString().replace('.000Z', 'Z');
}

export function findForecast<T extends { at: string }>(forecasts: T[], at: string | null): T | undefined {
  return at ? forecasts.find((point) => Date.parse(point.at) === Date.parse(at)) : undefined;
}
