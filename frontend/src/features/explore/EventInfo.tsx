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

export function eventPrice(event: EventItem) {
  return event.is_free === true ? '무료' : event.is_free === false ? '유료' : null;
}

/** 문화행사 정보의 운영 시간. '공연별 상이'처럼 시각이 없으면 원문 확인으로 돌린다. */
export function eventHours(event: EventItem) {
  return event.hours && /\d/.test(event.hours) ? event.hours : null;
}

export function EventInfo({ event, hours = false }: { event: EventItem; hours?: boolean }) {
  const time = hours ? eventHours(event) : null;
  return (
    <>
      <p className="text-xs leading-relaxed text-ink-muted">
        {[eventPeriod(event), event.venue, eventPrice(event)].filter(Boolean).join(' · ')}
      </p>
      {time && <p className="line-clamp-2 text-xs leading-relaxed text-ink-muted">{time}</p>}
    </>
  );
}
