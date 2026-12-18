/** TanStack Query 훅. 목록은 60초마다 자동 갱신한다. */
import { useQuery } from '@tanstack/react-query';
import { apiGet, queryString } from './client';
import type {
  ConfigResponse,
  ExploreEvents,
  HistoryResponse,
  LiveTransit,
  PlaceDetail,
  PlaceListResponse,
  RegionListResponse,
  SortOption,
} from './types';

const REFRESH_MS = 60_000;
const TRANSIT_REFRESH_MS = 30_000;

export interface PlaceFilters {
  categories: string[];
  levels: number[];
  sort: SortOption;
  q: string;
}

export function useConfig() {
  return useQuery({
    queryKey: ['config'],
    queryFn: ({ signal }) => apiGet<ConfigResponse>('/config', signal),
    staleTime: Infinity,
  });
}

export function useRegions() {
  return useQuery({
    queryKey: ['regions'],
    queryFn: ({ signal }) => apiGet<RegionListResponse>('/regions', signal),
    staleTime: 5 * 60_000,
  });
}

export function usePlaces(
  region: string, filters: PlaceFilters, forecastAt: string | null, comparison: number[] = [],
) {
  return useQuery({
    queryKey: ['places', region, filters, forecastAt, comparison],
    queryFn: async ({ signal }) => ({
      ...await apiGet<PlaceListResponse>(
        `/regions/${region}/places` +
          queryString({
            category: filters.categories.join(','),
            crowd_level: filters.levels.join(','),
            sort: filters.sort,
            q: filters.q,
            forecast_at: forecastAt,
            compare: comparison.join(','),
          }),
        signal,
      ),
      requestedForecast: forecastAt,
    }),
    refetchInterval: REFRESH_MS,
    staleTime: 30_000,
    placeholderData: (previous, query) => query?.queryKey[1] === region ? previous : undefined,
  });
}

export function useExploreEvents(region: string) {
  return useQuery({
    queryKey: ['explore-events', region],
    queryFn: ({ signal }) => apiGet<ExploreEvents>(`/regions/${region}/events`, signal),
    refetchInterval: REFRESH_MS,
    staleTime: 30_000,
  });
}

export function usePlace(placeId: number | null) {
  return useQuery({
    queryKey: ['place', placeId],
    queryFn: ({ signal }) => apiGet<PlaceDetail>(`/places/${placeId}`, signal),
    enabled: placeId != null,
    refetchInterval: REFRESH_MS,
    staleTime: 30_000,
  });
}

/** 열차 도착만 따로 자주 받는다. "3분 후"는 1분만 지나도 거짓이 된다. */
export function useLiveTransit(placeId: number | null) {
  return useQuery({
    queryKey: ['transit', placeId],
    queryFn: ({ signal }) => apiGet<LiveTransit>(`/places/${placeId}/transit`, signal),
    enabled: placeId != null,
    refetchInterval: TRANSIT_REFRESH_MS,
    staleTime: 0,
    gcTime: 0,
  });
}

export function useHistory(placeId: number | null, hours = 24) {
  return useQuery({
    queryKey: ['history', placeId, hours],
    queryFn: ({ signal }) =>
      apiGet<HistoryResponse>(`/places/${placeId}/history${queryString({ hours })}`, signal),
    enabled: placeId != null,
    staleTime: 5 * 60_000,
  });
}
