import type { EventItem } from '@/api/types';

export function eventDate(value: string) {
  return `${Number(value.slice(5, 7))}.${Number(value.slice(8, 10))}`;
}

export function eventPeriod(event: EventItem) {
  if (event.starts_on && event.ends_on) {
    const start = eventDate(event.starts_on);
    return event.starts_on === event.ends_on ? start : `${start}~${eventDate(event.ends_on)}`;
  }
  if (event.starts_on) return `${eventDate(event.starts_on)} 시작`;
  if (event.ends_on) return `${eventDate(event.ends_on)} 종료`;
  return event.period_text ?? '일정 확인 필요';
}

export function eventSourceUrl(url?: string | null) {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? parsed.href : null;
  } catch {
    return null;
  }
}

export function EventInfo({ event }: { event: EventItem }) {
  return (
    <p className="text-xs leading-relaxed text-ink-muted">
      {[eventPeriod(event), event.venue, event.is_free === true ? '무료' : null]
        .filter(Boolean).join(' · ')}
    </p>
  );
}
