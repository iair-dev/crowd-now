import type { PlaceDetail } from '@/api/types';
import { CrowdPill } from '@/components/CrowdPill';
import { FreshnessBadge } from '@/components/FreshnessBadge';
import { Skeleton } from '@/components/Skeleton';
import { categoryLabel, formatPopulation } from '@/lib/crowd';

interface Props {
  detail: PlaceDetail | undefined;
  onClose: () => void;
}

/**
 * 시트를 내려도 남는 한 줄. 여기까지가 "지금 어디 갈까"에 답하는 최소 정보다.
 * 이름·혼잡도·인구·관측 시각이 보이면 지도를 가리지 않고도 판단할 수 있다.
 */
export function PlaceSheetHeader({ detail, onClose }: Props) {
  return (
    <div className="flex items-start justify-between gap-3 pb-2">
      <div className="min-w-0">
        {detail ? (
          <>
            <h2 className="truncate text-base font-bold">{detail.place.name}</h2>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
              <CrowdPill level={detail.crowd.level} size="sm" />
              {formatPopulation(detail.crowd.ppltn_min, detail.crowd.ppltn_max) && (
                <span className="text-xs text-ink-muted">
                  {formatPopulation(detail.crowd.ppltn_min, detail.crowd.ppltn_max)}
                </span>
              )}
              <span className="text-xs text-ink-muted">
                {categoryLabel(detail.place.category)}
              </span>
              <FreshnessBadge freshness={detail.freshness} />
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
