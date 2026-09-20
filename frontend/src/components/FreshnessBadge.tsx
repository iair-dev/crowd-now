import type { Freshness } from '@/api/types';
import { relativeTime } from '@/lib/time';

interface Props {
  freshness?: Freshness | null;
  label?: string;
}

/** 관측 시각과 지연 여부. 오래된 값이면 사용자가 바로 알아채도록 문구를 바꾼다. */
export function FreshnessBadge({ freshness, label }: Props) {
  if (!freshness || freshness.status === 'unavailable') {
    return <span className="text-xs text-ink-muted">수집 대기</span>;
  }
  const text = relativeTime(freshness.observed_at);
  if (freshness.status === 'stale') {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-ink-muted">
        <span aria-hidden="true">⚠</span>
        {label ? `${label} ` : ''}
        {text} · 지연
      </span>
    );
  }
  return (
    <span className="text-xs text-ink-muted">
      {label ? `${label} ` : ''}
      {text}
    </span>
  );
}
