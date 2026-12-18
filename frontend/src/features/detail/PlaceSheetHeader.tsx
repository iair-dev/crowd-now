import type { PlaceDetail } from '@/api/types';
import { CrowdPill } from '@/components/CrowdPill';
import { FreshnessBadge } from '@/components/FreshnessBadge';
import { Skeleton } from '@/components/Skeleton';
import { clockTime, findForecast } from '@/lib/time';

interface Props {
  detail: PlaceDetail | undefined;
  onClose: () => void;
  forecastAt: string | null;
  timeLabel: string;
}

export function PlaceSheetHeader({ detail, forecastAt, timeLabel, onClose }: Props) {
  const forecast = detail && findForecast(detail.forecasts, forecastAt);
  return (
    <div className="flex items-start justify-between gap-3 pb-2">
      <div className="min-w-0">
        {detail ? (
          <>
            <h2 className="truncate text-base font-bold">{detail.place.name}</h2>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
              <span className="text-xs text-ink-muted">{timeLabel}</span>
              {forecastAt && !forecast?.level ? <span className="text-xs text-ink-muted">예상 없음</span>
                : <CrowdPill level={forecastAt ? forecast?.level :
                  detail.freshness.status === 'unavailable' ? null : detail.crowd.level} size="sm" />}
              {!forecastAt && (detail.freshness.status === 'fresh' ? (
                <span className="text-xs text-ink-muted">{clockTime(detail.freshness.observed_at)} 관측</span>
              ) : <FreshnessBadge freshness={detail.freshness} />)}
            </div>
          </>
        ) : (
          <>
            <Skeleton className="h-5 w-40" />
            <Skeleton className="mt-2 h-4 w-52" />
          </>
        )}
      </div>
      <button
        type="button"
        onClick={onClose}
        aria-label="상세 닫기"
        className="shrink-0 rounded-lg border border-line px-2 py-1 text-sm text-ink-muted hover:border-accent"
      >
        닫기
      </button>
    </div>
  );
}
