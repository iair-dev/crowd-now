import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useRankings } from '@/api/queries';
import type { RankingKind } from '@/api/types';
import { CrowdPill } from '@/components/CrowdPill';
import { FreshnessBadge } from '@/components/FreshnessBadge';
import { CardSkeleton } from '@/components/Skeleton';
import { EmptyState } from '@/components/EmptyState';
import { categoryLabel } from '@/lib/crowd';

const TABS: { kind: RankingKind; label: string; hint: string }[] = [
  { kind: 'least_crowded', label: '덜 붐비는 곳', hint: '지금 가장 여유로운 장소입니다.' },
  { kind: 'most_crowded', label: '붐비는 곳', hint: '지금 사람이 많은 장소입니다.' },
  { kind: 'with_events', label: '행사가 있는 곳', hint: '수집한 문화행사 정보가 있는 장소입니다. 행사별 일정을 확인해 주세요.' },
];

export function RankingsView({ region }: { region: string }) {
  const [kind, setKind] = useState<RankingKind>('least_crowded');
  const { data, isLoading } = useRankings(region, kind);
  const navigate = useNavigate();
  const active = TABS.find((tab) => tab.kind === kind)!;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="랭킹 종류">
        {TABS.map((tab) => (
          <button
            key={tab.kind}
            type="button"
            role="tab"
            aria-selected={tab.kind === kind}
            onClick={() => setKind(tab.kind)}
            className={`rounded-full border px-4 py-2 text-sm transition-colors ${
              tab.kind === kind
                ? 'border-accent bg-accent/10 text-accent'
                : 'border-line text-ink-muted hover:border-accent/50'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <p className="text-sm text-ink-muted">{active.hint} 최신 수집값이 있는 장소만 포함합니다.</p>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 5 }, (_, index) => (
            <CardSkeleton key={index} />
          ))}
        </div>
      ) : (data?.items.length ?? 0) === 0 ? (
        <EmptyState
          title="표시할 장소가 없습니다"
          description="수집이 시작되면 순위가 채워집니다."
        />
      ) : (
        <ol className="space-y-2">
          {data!.items.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => navigate(`/places/${item.id}`)}
                className="flex w-full items-center gap-3 rounded-xl border border-line bg-surface-raised p-3 text-left hover:border-accent/50"
              >
                <span className="w-6 shrink-0 text-center text-sm font-semibold text-ink-muted">
                  {item.rank}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium">{item.name}</span>
                  <span className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-ink-muted">
                    {categoryLabel(item.category)}
                    {item.event_count > 0 && <span>행사 {item.event_count}건</span>}
                    <FreshnessBadge freshness={item.freshness} />
                  </span>
                </span>
                <CrowdPill level={item.freshness.status === 'unavailable' ? null : item.crowd.level} size="sm" />
              </button>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
