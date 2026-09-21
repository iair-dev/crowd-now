import { Suspense, lazy, useMemo } from 'react';
import { useHistory, useLiveTransit, usePlace } from '@/api/queries';
import { CrowdPill } from '@/components/CrowdPill';
import { FreshnessBadge } from '@/components/FreshnessBadge';
import { Skeleton } from '@/components/Skeleton';
import { EmptyState } from '@/components/EmptyState';
import { facilitiesOf } from '@/features/map/facilities';
import { categoryLabel, crowdToken, formatPopulation } from '@/lib/crowd';
import { clockTime } from '@/lib/time';
import { FacilityList } from './FacilityList';
import { Facts, Section } from './Section';

const ForecastChart = lazy(() => import('./ForecastChart'));
const HistoryChart = lazy(() => import('./HistoryChart'));

interface Props {
  placeId: number;
  onClose?: () => void;
  focusedKey?: string | null;
  /** 지도를 쓸 수 있을 때만 넘어온다. 없으면 시설 목록을 누를 수 없게 그린다. */
  onFocusFacility?: (key: string) => void;
}

const TRAFFIC_LABELS = ['', '원활', '서행', '정체'];

export function PlaceDetailPanel({ placeId, onClose, focusedKey, onFocusFacility }: Props) {
  const { data, isLoading, error } = usePlace(placeId);
  const history = useHistory(placeId, 24);
  const live = useLiveTransit(placeId);
  const facilities = useMemo(() => facilitiesOf(data, live.data), [data, live.data]);

  if (isLoading) {
    return (
      <div className="space-y-4 p-4">
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }
  if (error || !data) {
    return (
      <div className="p-4">
        <EmptyState
          title="정보를 불러오지 못했습니다"
          description="잠시 후 다시 시도해 주세요."
        />
      </div>
    );
  }

  const { place, crowd, freshness, weather, air, traffic, parking, transit, bike, events } = data;
  const population = formatPopulation(crowd.ppltn_min, crowd.ppltn_max);
  const token = crowdToken(crowd.level);
  const waiting = freshness.status === 'unavailable';

  const weatherFacts = [
    weather?.temp != null && { label: '기온', value: `${weather.temp}°` },
    weather?.sensible_temp != null && { label: '체감', value: `${weather.sensible_temp}°` },
    weather?.humidity != null && { label: '습도', value: `${weather.humidity}%` },
    weather?.precip_type && { label: '강수', value: weather.precip_type },
    weather?.uv_level && { label: '자외선', value: weather.uv_level },
    air?.pm10_level && { label: '미세먼지', value: air.pm10_level },
    air?.pm25_level && { label: '초미세먼지', value: air.pm25_level },
    weather?.sunset && { label: '일몰', value: weather.sunset },
  ].filter(Boolean) as { label: string; value: string }[];

  const realtimeLots = (parking?.lots ?? []).filter((lot) => lot.realtime);
  // 도착 정보는 조회 시점에 다시 받은 값을 우선한다. 없으면 수집된 값으로 되돌아간다.
  const liveSubway = live.data?.live ? live.data.subway : null;
  const subway = (liveSubway ?? transit?.subway ?? []).filter(
    (station) => station.arrivals.length > 0,
  );
  const bus = (transit?.bus ?? []).filter((stop) => stop.arrivals.length > 0);
  const parkingFacilities = facilities.filter((item) => item.kind === 'parking');
  const bikeFacilities = facilities.filter((item) => item.kind === 'bike');
  const subwayFacilities = facilities.filter((item) => item.kind === 'subway');

  return (
    <article className="space-y-4 p-4">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="truncate text-lg font-bold">{place.name}</h2>
          <p className="mt-0.5 text-xs text-ink-muted">{categoryLabel(place.category)}</p>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="상세 닫기"
            className="rounded-lg border border-line px-2 py-1 text-sm text-ink-muted hover:border-accent"
          >
            닫기
          </button>
        )}
      </header>

      <Section title="지금 혼잡도" aside={<FreshnessBadge freshness={freshness} />}>
        {waiting ? (
          <p className="text-sm text-ink-muted">아직 수집되지 않은 장소입니다.</p>
        ) : (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <CrowdPill level={crowd.level} />
              {population && <span className="text-sm text-ink-muted">{population}</span>}
            </div>
            <p className="text-sm text-ink-muted">{crowd.message ?? token.description}</p>
            <p className="text-xs text-ink-muted">인구는 통신 데이터 기반 추정 범위입니다.</p>
          </div>
        )}
      </Section>

      {data.forecasts.length > 0 && (
        <Section title="앞으로 12시간 예상">
          <Suspense fallback={<Skeleton className="h-44 w-full" />}>
            <ForecastChart points={data.forecasts} />
          </Suspense>
        </Section>
      )}

      {weatherFacts.length > 0 && (
        <Section
          title="날씨와 대기질"
          aside={<FreshnessBadge freshness={data.detail_freshness} />}
        >
          <Facts items={weatherFacts} />
          {weather?.precip_msg && <p className="mt-2 text-xs text-ink-muted">{weather.precip_msg}</p>}
        </Section>
      )}

      {events.length > 0 && (
        <Section title={`진행 중인 행사 ${events.length}건`}>
          <ul className="space-y-2">
            {events.slice(0, 6).map((event, index) => (
              <li key={`${event.name}-${index}`} className="text-sm">
                {event.url ? (
                  <a
                    href={event.url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="font-medium text-accent underline underline-offset-2"
                  >
                    {event.name}
                  </a>
                ) : (
                  <span className="font-medium">{event.name}</span>
                )}
                <div className="text-xs text-ink-muted">
                  {[event.venue, event.period_text, event.is_free === true ? '무료' : null]
                    .filter(Boolean)
                    .join(' · ')}
                </div>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {(traffic?.level != null || subway.length > 0 || bus.length > 0) && (
        <Section
          title="가는 길"
          aside={
            liveSubway ? (
              <span className="rounded-full bg-crowd-1/15 px-2 py-0.5 text-xs font-medium text-crowd-1-ink">
                도착 실시간
                {live.data?.received_at ? ` · ${clockTime(live.data.received_at)}` : ''}
              </span>
            ) : undefined
          }
        >
          {traffic?.level != null && (
            <p className="mb-3 text-sm">
              도로 {TRAFFIC_LABELS[traffic.level] ?? traffic.label ?? ''}
              {traffic.avg_speed_kmh != null && (
                <span className="text-ink-muted"> · 평균 {traffic.avg_speed_kmh}km/h</span>
              )}
            </p>
          )}
          {subway.length > 0 && (
            <ul className="space-y-2">
              {subway.slice(0, 3).map((station, index) => (
                <li key={`${station.station}-${index}`} className="text-sm">
                  <span className="font-medium">
                    {station.station} {station.line}
                  </span>
                  <ul className="mt-1 space-y-0.5 text-xs text-ink-muted">
                    {station.arrivals.slice(0, 3).map((arrival, position) => (
                      <li key={position}>
                        {arrival.route} · {arrival.message ?? arrival.status ?? ''}
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          )}
          {subwayFacilities.length > 0 && (
            <div className="mt-3 border-t border-line pt-3">
              <FacilityList
                items={subwayFacilities}
                focusedKey={focusedKey}
                onFocus={onFocusFacility}
                limit={4}
              />
            </div>
          )}
          {!liveSubway && subway.length > 0 && (
            <p className="mt-2 text-xs text-ink-muted">
              도착 정보는 수집 시각 기준입니다. 실제와 다를 수 있습니다.
            </p>
          )}
          {bus.length > 0 && (
            <p className="mt-2 text-xs text-ink-muted">버스 정류소 {bus.length}곳 도착 정보 제공</p>
          )}
        </Section>
      )}

      {(parkingFacilities.length > 0 ||
        bikeFacilities.length > 0 ||
        realtimeLots.length > 0 ||
        (bike?.total_parked ?? 0) > 0) && (
        <Section title="주차와 따릉이">
          <Facts
            items={[
              realtimeLots.length > 0 && parking?.total_capacity != null
                ? {
                    label: `실시간 주차장 ${realtimeLots.length}곳`,
                    value: `${Math.max(0, (parking.total_capacity ?? 0) - (parking.total_occupied ?? 0))}면 여유`,
                  }
                : null,
              (parking?.lots?.length ?? 0) > 0
                ? { label: '주차장 전체', value: `${parking?.lots.length}곳` }
                : null,
              bike?.total_parked != null
                ? { label: '따릉이', value: `${bike.total_parked}대 거치` }
                : null,
            ].filter(Boolean) as { label: string; value: string }[]}
          />
          {realtimeLots.length === 0 && (parking?.lots?.length ?? 0) > 0 && (
            <p className="mt-2 text-xs text-ink-muted">
              이 장소의 주차장은 실시간 잔여 정보를 제공하지 않습니다.
            </p>
          )}
          {parkingFacilities.length > 0 && (
            <div className="mt-3 border-t border-line pt-3">
              <h4 className="mb-1 px-2 text-xs font-semibold text-ink-muted">주차장</h4>
              <FacilityList
                items={parkingFacilities}
                focusedKey={focusedKey}
                onFocus={onFocusFacility}
              />
            </div>
          )}
          {bikeFacilities.length > 0 && (
            <div className="mt-3 border-t border-line pt-3">
              <h4 className="mb-1 px-2 text-xs font-semibold text-ink-muted">따릉이 대여소</h4>
              <FacilityList
                items={bikeFacilities}
                focusedKey={focusedKey}
                onFocus={onFocusFacility}
              />
            </div>
          )}
        </Section>
      )}

      {(history.data?.points.length ?? 0) > 1 && (
        <Section title="최근 24시간 추이">
          <Suspense fallback={<Skeleton className="h-36 w-full" />}>
            <HistoryChart points={history.data!.points} />
          </Suspense>
        </Section>
      )}

      {data.demographics && (
        <Section title="찾는 사람들">
          <Facts
            items={[
              data.demographics.male_rate != null
                ? { label: '남성', value: `${data.demographics.male_rate}%` }
                : null,
              data.demographics.female_rate != null
                ? { label: '여성', value: `${data.demographics.female_rate}%` }
                : null,
              data.demographics.non_resident_rate != null
                ? { label: '비거주자', value: `${data.demographics.non_resident_rate}%` }
                : null,
            ].filter(Boolean) as { label: string; value: string }[]}
          />
        </Section>
      )}

      <p className="pb-2 text-xs text-ink-muted">출처: {data.attribution}</p>
    </article>
  );
}
