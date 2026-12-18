/** 상세에서 고른 주차장·따릉이·지하철역을 지도에 찍기 위한 공통 모양. */
import type { LiveTransit, PlaceDetail } from '@/api/types';

export type FacilityKind = 'parking' | 'bike' | 'subway';

export interface Facility {
  key: string;
  kind: FacilityKind;
  name: string;
  /** 마커 툴팁과 목록 두 번째 줄에 함께 쓰는 한 줄 설명 */
  detail: string;
  lat: number;
  lng: number;
}

export const FACILITY_TOKENS: Record<FacilityKind, { label: string; color: string }> = {
  parking: { label: '주차장', color: 'var(--color-facility-parking)' },
  bike: { label: '따릉이', color: 'var(--color-facility-bike)' },
  subway: { label: '지하철', color: 'var(--color-facility-subway)' },
};

function hasPoint(item: { lat?: number | null; lng?: number | null }): boolean {
  return typeof item.lat === 'number' && typeof item.lng === 'number';
}

function parkingDetail(lot: NonNullable<PlaceDetail['parking']>['lots'][number], unavailable: boolean): string {
  if (unavailable) return '주차 정보 갱신 지연';
  if (lot.realtime && lot.capacity != null && lot.capacity >= 0 && lot.occupied != null && lot.occupied >= 0) {
    return `${Math.max(0, lot.capacity - lot.occupied)}면 여유 / ${lot.capacity}면`;
  }
  if (lot.capacity != null) {
    return `${lot.capacity}면 · 실시간 정보 없음`;
  }
  return '실시간 정보 없음';
}

/**
 * 상세 응답에서 좌표가 있는 시설만 추린다.
 *
 * 지하철역은 실시간 응답이 있으면 그쪽을 쓴다. 역 좌표는 수집된 값에만 있으므로
 * 실시간 응답도 역 정보 자체는 저장된 값을 그대로 물고 온다.
 */
export function facilitiesOf(detail: PlaceDetail | undefined, live?: LiveTransit): Facility[] {
  if (!detail) return [];
  const out: Facility[] = [];

  for (const lot of detail.parking?.lots ?? []) {
    if (!hasPoint(lot)) continue;
    out.push({
      key: `parking:${lot.code ?? lot.name}`,
      kind: 'parking',
      name: lot.name ?? '주차장',
      detail: parkingDetail(lot, detail.detail_freshness?.status === 'unavailable'),
      lat: lot.lat!,
      lng: lot.lng!,
    });
  }

  for (const station of detail.bike?.stations ?? []) {
    if (!hasPoint(station)) continue;
    out.push({
      key: `bike:${station.id ?? station.name}`,
      kind: 'bike',
      name: station.name ?? '따릉이 대여소',
      detail:
        station.parked != null && station.racks != null
          ? `${station.parked}대 거치 / 거치대 ${station.racks}개`
          : station.parked != null ? `${station.parked}대 거치` : '거치 정보 없음',
      lat: station.lat!,
      lng: station.lng!,
    });
  }

  const stations = live?.subway?.length ? live.subway : (detail.transit?.subway ?? []);
  for (const station of stations) {
    if (!hasPoint(station)) continue;
    const next = station.arrivals[0];
    out.push({
      key: `subway:${station.station}-${station.line}`,
      kind: 'subway',
      name: `${station.station}역 ${station.line ? `${station.line}호선` : ''}`.trim(),
      detail: next ? `${next.route ?? ''} ${next.message ?? ''}`.trim() : '도착 정보 없음',
      lat: station.lat!,
      lng: station.lng!,
    });
  }

  return out;
}
