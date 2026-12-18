import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useLiveTransit, usePlace, usePlaces, useRegions } from '@/api/queries';
import type { PlaceFilters } from '@/api/queries';
import type { PlaceSummary } from '@/api/types';
import { facilitiesOf } from '@/features/map/facilities';
import { MapCanvas } from '@/features/map/MapCanvas';
import { FilterBar } from '@/features/places/FilterBar';
import { ForecastPicker } from '@/features/places/ForecastPicker';
import { PlaceList } from '@/features/places/PlaceList';
import { PlaceDetailPanel } from '@/features/detail/PlaceDetailPanel';
import { PlaceSheetHeader } from '@/features/detail/PlaceSheetHeader';
import { BottomSheet, sheetHeight, useViewportHeight, type Snap } from '@/components/BottomSheet';
import { EmptyState } from '@/components/EmptyState';
import { DESKTOP_QUERY, useMediaQuery } from '@/lib/media';
import { COMPARISON_LIMIT, DEFAULT_FILTERS, parseComparison, parseFilters, toggle, writeFilters } from '@/lib/url-state';
import { forecastTime, parseForecastTime } from '@/lib/time';
import { CROWD_LEVELS } from '@/lib/crowd';
import { CrowdPill } from '@/components/CrowdPill';

const SEOUL = { lat: 37.5665, lng: 126.978 };
const NO_PLACES: PlaceSummary[] = [];

export function HomePage() {
  const [params, setParams] = useSearchParams();
  const { placeId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  // 모바일에서 시트가 지도를 얼마나 덮을지. 데스크톱에서는 쓰이지 않는다.
  const [snap, setSnap] = useState<Snap>('half');
  const [focusedKey, setFocusedKey] = useState<string | null>(null);
  const [now, setNow] = useState(() => new Date());
  const [timeNotice, setTimeNotice] = useState(false);

  const filters = parseFilters(params);
  const comparisonIds = useMemo(() => parseComparison(params), [params]);
  const comparisonOnly = comparisonIds.length > 0 && params.get('only') === '1';
  const eventKey = params.get('event');
  const selectedId = placeId ? Number(placeId) : null;

  const { data: regions } = useRegions();
  const region = regions?.items[0];
  const regionCode = region?.code ?? 'seoul';
  const requestedTime = params.get('at');
  const forecastAt = parseForecastTime(requestedTime, now);
  const { data, isLoading, isPlaceholderData, error } = usePlaces(regionCode, filters, forecastAt, comparisonIds);
  const times = (data?.forecast_times ?? []).flatMap((at) => parseForecastTime(at, now) ?? []);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 5_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (requestedTime === null || forecastAt !== null) return;
    const next = new URLSearchParams(params);
    next.delete('at');
    setTimeNotice(true);
    setParams(next, { replace: true });
  }, [requestedTime, forecastAt, params, setParams]);

  const chooseTime = (at: string | null) => {
    const next = new URLSearchParams(params);
    if (at) next.set('at', at);
    else next.delete('at');
    setTimeNotice(false);
    setParams(next);
  };

  const updateFilters = useCallback(
    (next: PlaceFilters) => setParams(writeFilters(params, next), { replace: true }),
    [params, setParams],
  );

  const updateComparison = (ids: number[]) => {
    const next = new URLSearchParams(params);
    if (ids.length > 0) next.set('compare', ids.join(','));
    else {
      next.delete('compare');
      next.delete('only');
    }
    setParams(next, { replace: true });
  };

  const toggleComparisonView = () => {
    const next = new URLSearchParams(params);
    if (comparisonOnly) next.delete('only');
    else next.set('only', '1');
    setParams(next, { replace: true });
  };

  const open = useCallback((id: number) => {
    const next = new URLSearchParams(params);
    next.delete('event');
    const fromExplore = location.state?.fromExplore === true;
    navigate({ pathname: `/places/${id}`, search: next.toString() },
      { replace: fromExplore, state: fromExplore ? location.state : null });
  }, [navigate, params, location.state]);

  // 지도에서 고르면 요약만 띄워 지도를 가리지 않는다. 목록에서 고르면 이미
  // 시트를 펼친 상태이므로 그 높이를 유지한다. 갑자기 접히면 흐름이 끊긴다.
  const selectFromMap = useCallback(
    (id: number) => {
      open(id);
      setSnap('peek');
    },
    [open],
  );

  const selectFromList = useCallback(
    (id: number) => {
      open(id);
      setSnap((current) => (current === 'peek' ? 'half' : current));
    },
    [open],
  );

  const closeDetail = useCallback(() => {
    if (location.state?.fromExplore === true) navigate(-1);
    else {
      const next = new URLSearchParams(params);
      next.delete('event');
      navigate({ pathname: '/', search: next.toString() });
    }
    setSnap('half');
  }, [location.state, navigate, params]);

  // 상세와 같은 쿼리 키라 캐시를 함께 쓴다. 지도에 시설을 찍기 위해 여기서도 읽는다.
  const detail = usePlace(selectedId);
  const liveTransit = useLiveTransit(selectedId);
  const facilities = useMemo(
    () => facilitiesOf(detail.data, liveTransit.data),
    [detail.data, liveTransit.data],
  );

  // 다른 장소로 옮기면 앞서 고른 시설은 의미가 없다.
  useEffect(() => setFocusedKey(null), [selectedId]);

  const focusFacility = useCallback((key: string | null) => {
    setFocusedKey(key);
    // 고른 곳이 지도에 보여야 하므로 시트를 내린다. 상세는 그대로 남는다.
    setSnap('peek');
  }, []);

  const switchingTime = isPlaceholderData && data?.requestedForecast !== forecastAt;
  const searchPlaces = switchingTime ? NO_PLACES : (data?.items ?? NO_PLACES);
  const comparisonPlaces = useMemo(() => comparisonIds.flatMap((id) => {
    const place = data?.comparison?.find((item) => item.id === id)
      ?? (isPlaceholderData ? data?.items.find((item) => item.id === id) : undefined);
    if (!place) return [];
    return [switchingTime ? { ...place, forecast: null } : place];
  }), [comparisonIds, data, isPlaceholderData, switchingTime]);
  const places = comparisonOnly ? comparisonPlaces : searchPlaces;
  const mapPlaces = useMemo(() => comparisonOnly ? comparisonPlaces : [
    ...searchPlaces, ...comparisonPlaces.filter((place) => !searchPlaces.some(({ id }) => id === place.id)),
  ], [comparisonOnly, comparisonPlaces, searchPlaces]);
  const displayedTime = forecastAt ?? (switchingTime ? null : data?.forecast_at ?? null);
  const forecastLabel = displayedTime ? `${forecastTime(displayedTime, now)} 예상` : '예상';
  const timeLabel = forecastAt ? forecastLabel : '최근 관측';

  // 모바일에서는 시트가 지도 아래쪽을 덮는다. 그만큼을 빼고 화면을 맞춰야
  // 마커가 시트 뒤로 숨지 않는다.
  const desktop = useMediaQuery(DESKTOP_QUERY);
  const viewport = useViewportHeight();
  const bottomInset = desktop ? 0 : sheetHeight(snap, viewport);

  if (error) {
    return (
      <EmptyState
        title="목록을 불러오지 못했습니다"
        description="서버 상태를 확인한 뒤 새로고침해 주세요."
      />
    );
  }

  return (
    <div className="md:grid md:grid-cols-[1fr_380px] md:gap-4">
      {/* 모바일에서 지도는 헤더 아래를 통째로 채우는 배경이다. 시트가 그 위를 덮는
          정도만 달라진다. 데스크톱에서는 평소처럼 왼쪽 칸에 들어간다. */}
      <div className="fixed inset-x-0 bottom-0 top-14 md:sticky md:top-20 md:h-[calc(100vh-13rem)] md:overflow-hidden md:rounded-xl md:border md:border-line">
        <MapCanvas
          places={mapPlaces}
          comparisonIds={comparisonIds}
          resultCount={places.length}
          selectedId={selectedId}
          onSelect={selectFromMap}
          center={region ? { lat: region.center.lat, lng: region.center.lng } : SEOUL}
          facilities={facilities}
          focusedKey={focusedKey}
          onFocusFacility={focusFacility}
          bottomInset={bottomInset}
          forecast={forecastAt !== null}
        />
        <div
          className="pointer-events-none absolute inset-x-2 z-10 mx-auto flex w-fit flex-wrap items-center justify-center gap-1 rounded-xl border border-line bg-surface/95 px-1.5 py-1 shadow-sm"
          style={{ bottom: bottomInset + 8 }}
          aria-label={`지도 범례 · ${timeLabel}`}
        >
          <span className="px-1 text-xs font-semibold">{timeLabel}</span>
          {CROWD_LEVELS.map((level) => <CrowdPill key={level} level={level} size="sm" showIcon={false} />)}
          {forecastAt && <span className="rounded-full bg-crowd-none/15 px-2 py-0.5 text-xs text-ink-muted">예상 없음</span>}
        </div>
      </div>

      <div className="md:sticky md:top-20 md:max-h-[calc(100vh-13rem)] md:overflow-y-auto">
        <BottomSheet
          snap={snap}
          onSnapChange={setSnap}
          role={selectedId != null ? 'dialog' : undefined}
          label={selectedId != null ? '장소 상세' : undefined}
          header={
            selectedId != null ? (
              <PlaceSheetHeader detail={detail.data} forecastAt={forecastAt} timeLabel={timeLabel}
                onClose={closeDetail} />
            ) : null
          }
        >
          {selectedId != null ? (
            <PlaceDetailPanel
              placeId={selectedId}
              focusedKey={focusedKey}
              onFocusFacility={focusFacility}
              forecastAt={forecastAt}
              now={now}
              eventKey={eventKey}
            />
          ) : (
            <div className="space-y-2 px-3 pb-2 md:p-0">
              {!comparisonOnly && <FilterBar filters={filters} onChange={updateFilters} timeLabel={timeLabel} />}
              <ForecastPicker times={times} selected={forecastAt} now={now} onChange={chooseTime} />
              {timeNotice && <p role="status" className="text-xs text-ink-muted">선택할 수 없는 시각입니다. 최근 관측으로 돌아왔어요.</p>}
              {comparisonIds.length > 0 && (
                <div className="flex items-center gap-2 rounded-xl border border-line bg-surface-raised px-2.5 text-xs">
                  <span className="mr-auto font-semibold" aria-live="polite">고정 {comparisonIds.length}/{COMPARISON_LIMIT}</span>
                  <button type="button" aria-pressed={comparisonOnly} onClick={toggleComparisonView}
                    className="min-h-11 rounded-lg px-2 font-medium text-accent aria-pressed:bg-accent/10">
                    선택한 곳만
                  </button>
                  <button type="button" onClick={() => updateComparison([])}
                    className="min-h-11 px-1.5 text-ink-muted">모두 해제</button>
                </div>
              )}
              <PlaceList
                places={places}
                selectedId={selectedId}
                onSelect={selectFromList}
                loading={isLoading || (switchingTime && !comparisonOnly)}
                onReset={() => updateFilters(DEFAULT_FILTERS)}
                forecastMode={forecastAt !== null}
                forecastLabel={forecastLabel}
                comparisonOnly={comparisonOnly}
                comparisonIds={comparisonIds}
                comparisonFull={comparisonIds.length === COMPARISON_LIMIT}
                onToggleComparison={(id) => {
                  if (comparisonIds.includes(id) || comparisonIds.length < COMPARISON_LIMIT) {
                    updateComparison(toggle(comparisonIds, id));
                  }
                }}
              />
              {/* 모바일에서는 푸터가 시트에 가려 닿지 않는다. 출처는 여기서 밝힌다. */}
              <p className="pb-2 text-center text-xs text-ink-muted md:hidden">
                출처: {region?.attribution ?? '서울 열린데이터광장 · 서울시 실시간 도시데이터 · 서울시 문화행사 정보'}
              </p>
            </div>
          )}
        </BottomSheet>
      </div>
    </div>
  );
}
