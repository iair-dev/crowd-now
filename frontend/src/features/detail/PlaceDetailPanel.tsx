import { Suspense, lazy, useMemo, useState } from 'react';
import { useHistory, useLiveTransit, usePlace } from '@/api/queries';
import { CrowdPill } from '@/components/CrowdPill';
import { FreshnessBadge } from '@/components/FreshnessBadge';
import { Skeleton } from '@/components/Skeleton';
import { EmptyState } from '@/components/EmptyState';
import { facilitiesOf } from '@/features/map/facilities';
import { crowdToken, formatPopulation } from '@/lib/crowd';
import { clockTime, seoulDate } from '@/lib/time';
import { EventInfo, eventHours, eventPrice, eventSourceUrl } from '@/features/explore/EventInfo';
import { ArrivalForecast } from './ArrivalForecast';
import { FacilityList } from './FacilityList';
import { Facts, Section } from './Section';

const HistoryChart = lazy(() => import('./HistoryChart'));

interface Props {
  placeId: number;
  forecastAt: string | null;
  now: Date;
  eventKey?: string | null;
  focusedKey?: string | null;
  /** 지도를 쓸 수 있을 때만 넘어온다. 없으면 시설 목록을 누를 수 없게 그린다. */
  onFocusFacility?: (key: string) => void;
}

const TRAFFIC_LABELS = ['', '원활', '서행', '정체'];

export function PlaceDetailPanel({ placeId, forecastAt, now, eventKey, focusedKey, onFocusFacility }: Props) {
  const { data, isLoading, error } = usePlace(placeId);
  const [expandedEventsAt, setExpandedEventsAt] = useState<number | null>(null);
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

  const { crowd, freshness, weather, air, traffic, parking, transit, bike } = data;
  const event = eventKey ? data.events.find((item) => item.external_key === eventKey) : undefined;
  const events = data.events.filter((item) => item !== event);
  const sourceUrl = eventSourceUrl(event?.url);
  const population = formatPopulation(crowd.ppltn_min, crowd.ppltn_max);
  const token = crowdToken(crowd.level);
  const waiting = freshness.status === 'unavailable';
  const usual = !waiting && data.baseline?.relative === 'quieter' ? data.baseline : null;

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

  const parkingUnavailable = data.detail_freshness?.status === 'unavailable';
  const liveParking = parkingUnavailable ? [] : (parking?.lots ?? []).flatMap((lot) => {
    const { capacity, occupied } = lot;
    if (!lot.realtime || capacity == null || occupied == null || capacity < 0 || occupied < 0) return [];
    return [{ free: Math.max(0, capacity - occupied), at: lot.observed_at }];
  });
  const free = liveParking.reduce((sum, lot) => sum + lot.free, 0);
  const parkingTimes = liveParking.flatMap((lot) => lot.at ?? []);
  const parkingTime = parkingTimes.length === liveParking.length
    ? parkingTimes.sort((a, b) => Date.parse(a) - Date.parse(b))[0] : null;
  const today = seoulDate(now);
  const allEvents = expandedEventsAt === placeId;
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
      {eventKey && (
        <Section title={event ? '선택한 행사' : '행사 일정'}>
          {event ? (
            <div className="space-y-2">
              <p className="font-semibold">{event.name}</p>
              <EventInfo event={event} />
              {eventHours(event)
                ? <p className="text-sm">운영 시간 {eventHours(event)}</p>
                : <p className="text-xs text-ink-muted">운영 시간과 회차는 주최 기관에서 확인해 주세요.</p>}
              {event.fee && <p className="text-sm">요금 {event.fee}</p>}
              {sourceUrl && <a href={sourceUrl} target="_blank" rel="noreferrer noopener"
                className="inline-flex min-h-11 items-center text-sm font-medium text-accent underline underline-offset-2">
                행사 원문 확인
              </a>}
            </div>
          ) : <p className="text-sm text-ink-muted">선택한 행사가 최신 목록에 없어요.</p>}
        </Section>
      )}
      {!event && <Section title="최근 관측" aside={<FreshnessBadge freshness={freshness} />}>
        {waiting ? (
          <p className="text-sm text-ink-muted">아직 수집되지 않은 장소입니다.</p>
        ) : (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <CrowdPill level={crowd.level} />
              {usual && <span className="rounded-full bg-accent/10 px-2 py-0.5 text-xs font-medium text-accent">평소보다 한산</span>}
            </div>
            <p className="text-sm text-ink-muted">{crowd.message ?? token.description}</p>
            {usual && (
              <p className="text-xs text-ink-muted">
                최근 {usual.sample_count}주 같은 요일·시간 평소 {formatPopulation(usual.median_ppltn, usual.median_ppltn)}
              </p>
            )}
          </div>
        )}
      </Section>}

      <ArrivalForecast data={data} forecastAt={forecastAt} now={now} />

      {(events.length > 0 || (!event && data.events_freshness)) && (
        <Section title={event ? '다른 주변 행사' : events.length > 0 ? `주변 행사 ${events.length}건` : '주변 행사'}>
          {data.events_freshness && data.events_freshness.status !== 'fresh' && (
            <p className="mb-2 text-xs text-ink-muted">행사 정보 갱신 지연</p>
          )}
          {events.length === 0 && <p className="text-sm text-ink-muted">표시할 행사 정보가 없습니다.</p>}
          <ul className="space-y-2">
            {(allEvents ? events : events.slice(0, 3)).map((event, index) => (
              <li key={`${event.name}-${index}`} className="text-sm">
                {eventSourceUrl(event.url) ? (
                  <a
                    href={eventSourceUrl(event.url) ?? undefined}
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
                  {[event.starts_on === today ? '오늘 시작' : null, event.venue, event.period_text ??
                    (event.starts_on && event.ends_on ? `${event.starts_on}~${event.ends_on}` : '일정 확인 필요'),
                    eventPrice(event)]
                    .filter(Boolean)
                    .join(' · ')}
                </div>
                {eventHours(event) && <div className="line-clamp-1 text-xs text-ink-muted">{eventHours(event)}</div>}
              </li>
            ))}
          </ul>
          {events.length > 3 && (
            <button type="button" className="mt-2 min-h-11 rounded-lg border border-line px-3 text-sm text-accent"
              aria-expanded={allEvents} onClick={() => setExpandedEventsAt(allEvents ? null : placeId)}>
              {allEvents ? '행사 접기' : `전체 ${events.length}건 보기`}
            </button>
          )}
        </Section>
      )}

      {data.detail_freshness?.status !== 'unavailable' && weatherFacts.length > 0 && (
        <Section
          title="날씨와 대기질"
          aside={<FreshnessBadge freshness={data.detail_freshness} />}
        >
          <Facts items={weatherFacts} />
          {weather?.precip_msg && <p className="mt-2 text-xs text-ink-muted">{weather.precip_msg}</p>}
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
        liveParking.length > 0 ||
        (bike?.total_parked ?? 0) > 0) && (
        <Section title="주차와 따릉이">
          <Facts
            items={[
              liveParking.length > 0
                ? {
                    label: `잔여 확인 ${liveParking.length}곳`,
                    value: `${free}면 여유 · ${parkingTime ? `${clockTime(parkingTime)} 기준` : '기준 시각 미제공'}`,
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
          {liveParking.length === 0 && (parking?.lots?.length ?? 0) > 0 && (
            <p className="mt-2 text-xs text-ink-muted">
              {parkingUnavailable ? '주차 정보 갱신 지연' : '잔여 면수를 확인할 수 없습니다.'}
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

      <details className="space-y-3 rounded-xl border border-line p-3">
        <summary className="cursor-pointer text-sm font-semibold">더 알아보기</summary>
        {!waiting && population && <p className="text-sm">{population} · 통신 데이터 기반 추정 범위</p>}
        {(history.data?.points.length ?? 0) > 1 && (
          <Section title="최근 24시간 추이">
            <Suspense fallback={<Skeleton className="h-36 w-full" />}>
              <HistoryChart points={history.data!.points} />
            </Suspense>
          </Section>
        )}

        {!waiting && data.demographics && (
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
      </details>

      <p className="pb-2 text-xs text-ink-muted">출처: {data.attribution}</p>
    </article>
  );
}
