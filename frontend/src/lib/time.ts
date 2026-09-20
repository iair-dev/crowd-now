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
    hour12: false,
    timeZone: SEOUL,
  });
}

export function hourLabel(iso?: string | null): string {
  if (!iso) return '';
  const value = new Date(iso);
  if (Number.isNaN(value.getTime())) return '';
  const hour = value.toLocaleString('ko-KR', { hour: 'numeric', hour12: false, timeZone: SEOUL });
  return hour.replace(/[^0-9]/g, '') + '시';
}
