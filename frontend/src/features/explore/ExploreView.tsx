import { Link, useSearchParams } from 'react-router-dom';
import { useExploreEvents, usePlaces } from '@/api/queries';
import type { ExploreEvent } from '@/api/types';
import { CrowdPill } from '@/components/CrowdPill';
import { EmptyState } from '@/components/EmptyState';
import { CardSkeleton } from '@/components/Skeleton';
import { categoryLabel, crowdToken } from '@/lib/crowd';
import { clockTime } from '@/lib/time';
import { DEFAULT_FILTERS, toggle } from '@/lib/url-state';
import { EventInfo, eventDate } from './EventInfo';

const VIEWS = [
  { value: 'events', label: '행사' },
  { value: 'quiet', label: '여유로운 곳' },
  { value: 'busy', label: '붐비는 곳' },
] as const;

const SECTIONS = [
  { key: 'starting_today', title: '오늘 시작', empty: '오늘 시작으로 확인된 행사가 없어요.' },
  { key: 'ending_this_weekend', title: '이번 주말 종료', empty: '이번 주말에 끝나는 것으로 확인된 행사가 없어요.' },
  { key: 'free_today', title: '무료 행사', empty: '오늘 일정에 있는 무료 행사가 확인되지 않았어요.' },
] as const;

function useExploreSections() {
  const [params, setParams] = useSearchParams();
  const expanded = params.getAll('all');
  const toggleSection = (key: string) => {
    const next = new URLSearchParams(params);
    next.delete('all');
    toggle(expanded, key).forEach((value) => next.append('all', value));
    setParams(next, { replace: true, preventScrollReset: true });
  };
  return { params, expanded, toggleSection };
}

function ExploreEventList({ region }: { region: string }) {
  const { data, isPending, isError, refetch } = useExploreEvents(region);
  const { params, expanded, toggleSection } = useExploreSections();

  if (isPending) return <CardSkeleton />;
  if (isError || !data) {
    return <EmptyState title="행사 정보를 불러오지 못했어요" action={
      <button type="button" className="min-h-11 rounded-lg border border-line px-3 text-sm" onClick={() => void refetch()}>
        다시 시도
      </button>
    } />;
  }

  const detailsLink = (event: ExploreEvent) => {
    const search = new URLSearchParams({ event: event.external_key });
    const comparison = params.get('compare');
    if (comparison) search.set('compare', comparison);
    return { pathname: `/places/${event.place_id}`, search: search.toString() };
  };

  return (
    <div className="grid items-start gap-4 lg:grid-cols-3">
      {SECTIONS.map(({ key, title, empty }) => {
        const events = data[key];
        const showAll = expanded.includes(key);
        const dates = key === 'ending_this_weekend' ? `${eventDate(data.weekend_start)}~${eventDate(data.weekend_end)}` : eventDate(data.today);
        return (
          <section key={key} aria-labelledby={key} className="min-w-0 rounded-2xl border border-line bg-surface-raised p-3 sm:p-4">
            <header className="flex items-baseline justify-between gap-2 px-1 pb-2">
              <h2 id={key} className="font-semibold">{title}</h2>
              <span className="shrink-0 text-xs tabular-nums text-ink-muted">{dates} · {events.length}건</span>
            </header>
            {events.length === 0 && <p className="px-1 py-3 text-sm text-ink-muted">{empty}</p>}
            <ul id={`${key}-events`} className="divide-y divide-line">
              {(showAll ? events : events.slice(0, 3)).map((event) => (
                <li key={`${event.place_id}-${event.external_key}`}>
                  <Link to={detailsLink(event)} state={{ fromExplore: true }}
                    className="block rounded-md px-1 py-3 hover:bg-surface-sunken">
                    <span className="block text-sm leading-snug font-semibold break-words">{event.name}</span>
                    <span className="mt-1 block text-xs text-accent">{event.place_name}</span>
                    <EventInfo event={event} hours />
                  </Link>
                </li>
              ))}
            </ul>
            {events.length > 3 && (
              <button type="button" aria-expanded={showAll} aria-controls={`${key}-events`}
                onClick={() => toggleSection(key)} className="mt-1 min-h-11 w-full rounded-lg bg-surface-sunken px-3 text-sm font-medium">
                {showAll ? `${title} 접기` : `${title} ${events.length}건 모두 보기`}
              </button>
            )}
          </section>
        );
      })}
    </div>
  );
}

function ExploreCrowdList({ region, busy }: { region: string; busy: boolean }) {
  const { data, isPending, isError, refetch } = usePlaces(region, DEFAULT_FILTERS, null);
  const { params, expanded, toggleSection } = useExploreSections();

  if (isPending) return <CardSkeleton />;
  if (isError || !data) {
    return <EmptyState title="장소를 불러오지 못했어요" action={
      <button type="button" className="min-h-11 rounded-lg border border-line px-3 text-sm" onClick={() => void refetch()}>
        다시 시도
      </button>
    } />;
  }

  const levels = busy ? [4, 3] : [1, 2];
  const fresh = data.items.filter((place) => place.freshness.status === 'fresh');
  const search = new URLSearchParams();
  const comparison = params.get('compare');
  if (comparison) search.set('compare', comparison);
  return (
    <div className="grid items-start gap-4 md:grid-cols-2">
      {levels.map((level) => {
        const places = fresh.filter((place) => place.crowd.level === level);
        const key = `crowd-${level}`;
        const showAll = expanded.includes(key);
        return (
          <section key={level} aria-label={crowdToken(level).label}
            className="min-w-0 rounded-2xl border border-line bg-surface-raised p-3 sm:p-4">
            <header className="flex items-center justify-between px-1 pb-2">
              <h2><CrowdPill level={level} /></h2>
              <span className="text-xs tabular-nums text-ink-muted">{places.length}곳</span>
            </header>
            {places.length === 0 && <p className="px-1 py-3 text-sm text-ink-muted">이 단계의 최신 관측이 없어요.</p>}
            <ul id={key} className="divide-y divide-line">
              {(showAll ? places : places.slice(0, 8)).map((place) => (
                <li key={place.id}>
                  <Link to={{ pathname: `/places/${place.id}`, search: search.toString() }} state={{ fromExplore: true }}
                    className="flex min-h-12 flex-wrap items-center justify-between gap-x-3 rounded-md px-1 py-2 hover:bg-surface-sunken">
                    <span className="min-w-0 text-sm font-medium break-words">{place.name}</span>
                    <span className="text-xs tabular-nums text-ink-muted">
                      {categoryLabel(place.category)} · {clockTime(place.freshness.observed_at)} 관측
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
            {places.length > 8 && (
              <button type="button" aria-expanded={showAll} aria-controls={key} onClick={() => toggleSection(key)}
                className="mt-1 min-h-11 w-full rounded-lg bg-surface-sunken px-3 text-sm font-medium">
                {showAll ? `${crowdToken(level).label} 접기` : `${crowdToken(level).label} ${places.length}곳 모두 보기`}
              </button>
            )}
          </section>
        );
      })}
    </div>
  );
}

export function ExploreView({ region }: { region: string }) {
  const [params, setParams] = useSearchParams();
  const value = params.get('view');
  const view = value === 'quiet' || value === 'busy' ? value : 'events';

  return (
    <>
      <nav aria-label="둘러보기 항목" className="flex flex-wrap gap-1.5">
        {VIEWS.map(({ value: key, label }) => (
          <button key={key} type="button" aria-pressed={key === view}
            onClick={() => {
              const next = new URLSearchParams(params);
              if (key === 'events') next.delete('view');
              else next.set('view', key);
              setParams(next);
            }}
            className="min-h-11 rounded-full border border-line px-3 text-sm font-medium aria-pressed:border-accent aria-pressed:bg-accent/10 aria-pressed:text-accent">
            {label}
          </button>
        ))}
      </nav>
      {view === 'events' ? <ExploreEventList region={region} /> : <ExploreCrowdList region={region} busy={view === 'busy'} />}
    </>
  );
}
