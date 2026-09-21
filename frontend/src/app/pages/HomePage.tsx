import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useLiveTransit, usePlace, usePlaces, useRegions } from '@/api/queries';
import type { PlaceFilters } from '@/api/queries';
import { facilitiesOf } from '@/features/map/facilities';
import { MapCanvas } from '@/features/map/MapCanvas';
import { FilterBar } from '@/features/places/FilterBar';
import { PlaceList } from '@/features/places/PlaceList';
import { PlaceDetailPanel } from '@/features/detail/PlaceDetailPanel';
import { EmptyState } from '@/components/EmptyState';
import { DEFAULT_FILTERS, parseFilters, writeFilters } from '@/lib/url-state';

const SEOUL = { lat: 37.5665, lng: 126.978 };

export function HomePage() {
  const [params, setParams] = useSearchParams();
  const { placeId } = useParams();
  const navigate = useNavigate();
  const [mobileView, setMobileView] = useState<'map' | 'list'>('list');
  const [focusedKey, setFocusedKey] = useState<string | null>(null);

  const filters = parseFilters(params);
  const selectedId = placeId ? Number(placeId) : null;

  const { data: regions } = useRegions();
  const region = regions?.items[0];
  const regionCode = region?.code ?? 'seoul';
  const { data, isLoading, error } = usePlaces(regionCode, filters);

  const updateFilters = useCallback(
    (next: PlaceFilters) => setParams(writeFilters(params, next), { replace: true }),
    [params, setParams],
  );

  const select = useCallback(
    (id: number) => navigate({ pathname: `/places/${id}`, search: params.toString() }),
    [navigate, params],
  );

  const closeDetail = useCallback(
    () => navigate({ pathname: '/', search: params.toString() }),
    [navigate, params],
  );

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
    // 모바일은 목록과 지도가 한 화면에 없다. 고른 곳을 보여주려면 지도로 넘어가야 한다.
    setMobileView('map');
  }, []);

  const places = data?.items ?? [];

  if (error) {
    return (
      <EmptyState
        title="목록을 불러오지 못했습니다"
        description="서버 상태를 확인한 뒤 새로고침해 주세요."
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex gap-2 md:hidden" role="group" aria-label="보기 전환">
        {(['list', 'map'] as const).map((view) => (
          <button
            key={view}
            type="button"
            aria-pressed={mobileView === view}
            onClick={() => setMobileView(view)}
            className={`flex-1 rounded-lg border px-3 py-2 text-sm ${
              mobileView === view
                ? 'border-accent bg-accent/10 text-accent'
                : 'border-line text-ink-muted'
            }`}
          >
            {view === 'list' ? '목록' : '지도'}
          </button>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-[1fr_380px]">
        <div
          className={`${mobileView === 'map' ? 'block' : 'hidden'} h-[60vh] overflow-hidden rounded-xl border border-line md:sticky md:top-20 md:block md:h-[calc(100vh-13rem)]`}
        >
          <MapCanvas
            places={places}
            selectedId={selectedId}
            onSelect={select}
            center={region ? { lat: region.center.lat, lng: region.center.lng } : SEOUL}
            facilities={facilities}
            focusedKey={focusedKey}
            onFocusFacility={setFocusedKey}
          />
        </div>

        <div
          className={`${mobileView === 'list' ? 'block' : 'hidden'} md:sticky md:top-20 md:block md:max-h-[calc(100vh-13rem)] md:overflow-y-auto`}
        >
          {/* 상세는 한 번만 그린다. 모바일에서는 바텀시트, 데스크톱에서는 목록 자리의 카드가 된다. */}
          {selectedId != null && (
            <div
              role="dialog"
              aria-label="장소 상세"
              className="fixed inset-x-0 bottom-0 z-50 max-h-[88vh] overflow-y-auto rounded-t-2xl border border-line bg-surface shadow-2xl md:static md:z-auto md:max-h-none md:rounded-xl md:bg-surface-raised md:shadow-none"
            >
              <PlaceDetailPanel
                placeId={selectedId}
                onClose={closeDetail}
                focusedKey={focusedKey}
                onFocusFacility={focusFacility}
              />
            </div>
          )}
          <div className={`space-y-4 ${selectedId != null ? 'md:hidden' : ''}`}>
            <FilterBar filters={filters} onChange={updateFilters} total={data?.total ?? 0} />
            <PlaceList
              places={places}
              selectedId={selectedId}
              onSelect={select}
              loading={isLoading && places.length === 0}
              onReset={() => updateFilters(DEFAULT_FILTERS)}
            />
          </div>
        </div>
      </div>

      {/* 모바일 바텀시트 뒤를 덮는 배경. 눌러서 닫는다. */}
      {selectedId != null && (
        <div
          className="fixed inset-0 z-40 bg-black/40 md:hidden"
          onClick={closeDetail}
          aria-hidden="true"
        />
      )}

    </div>
  );
}
