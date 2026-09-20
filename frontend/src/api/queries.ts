/** TanStack Query 훅. 목록은 60초마다 자동 갱신한다. */
import { useQuery } from '@tanstack/react-query';
import { apiGet, queryString } from './client';
import type {
  ConfigResponse,
  HistoryResponse,
  PlaceDetail,
  PlaceListResponse,
  RankingKind,
  RankingResponse,
  RegionListResponse,
  SortOption,
} from './types';

const REFRESH_MS = 60_000;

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

export function usePlaces(region: string, filters: PlaceFilters) {
  return useQuery({
    queryKey: ['places', region, filters],
    queryFn: ({ signal }) =>
      apiGet<PlaceListResponse>(
        `/regions/${region}/places` +
          queryString({
            category: filters.categories.join(','),
            crowd_level: filters.levels.join(','),
            sort: filters.sort,
            q: filters.q,
          }),
        signal,
      ),
    refetchInterval: REFRESH_MS,
    staleTime: 30_000,
    placeholderData: (previous) => previous,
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

export function useHistory(placeId: number | null, hours = 24) {
  return useQuery({
    queryKey: ['history', placeId, hours],
    queryFn: ({ signal }) =>
      apiGet<HistoryResponse>(`/places/${placeId}/history${queryString({ hours })}`, signal),
    enabled: placeId != null,
    staleTime: 5 * 60_000,
  });
}

export function useRankings(region: string, kind: RankingKind, limit = 10) {
  return useQuery({
    queryKey: ['rankings', region, kind, limit],
    queryFn: ({ signal }) =>
      apiGet<RankingResponse>(`/regions/${region}/rankings${queryString({ kind, limit })}`, signal),
    refetchInterval: REFRESH_MS,
    staleTime: 30_000,
  });
}
