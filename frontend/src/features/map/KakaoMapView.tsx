import { useEffect, useMemo, useRef, useState } from 'react';
import type { PlaceSummary } from '@/api/types';
import { markerCrowd } from '@/lib/crowd';
import { FACILITY_TOKENS, type Facility } from './facilities';
import type { KakaoLatLng, KakaoMap, KakaoMouseEvent, KakaoOverlay } from './useKakaoLoader';

/** 장소 범위를 계산하기 전에 쓰는 초기 축척. 서울 전역이 들어오는 값이다. */
const KAKAO_FALLBACK_LEVEL = 8;
/** Kakao의 level은 작을수록 가깝다. 장소를 고르면 동네가, 시설을 고르면 길이 보이게 당긴다. */
const PLACE_LEVEL = 6;
const FACILITY_LEVEL = 4;
/**
 * 서울 전역이 들어오는 축척에서 121개를 다 찍으면 마커의 98%가 이웃과 24px 안에 붙는다.
 * 손끝이 닿는 범위가 그보다 넓어 원하는 곳을 고를 수 없다. 멀리 볼 때는 주요 장소만
 * 남기고, 당길수록 나머지를 드러낸다.
 */
const THIN_FROM_LEVEL = 7;
const THIN_ABOVE_COUNT = 40;
/** 이보다 좁으면 마커가 서로 붙는다. 넓은 화면에서는 121개를 다 찍어도 고를 수 있다. */
const THIN_UNDER_WIDTH = 700;
/** 마커를 정확히 짚지 않아도 이만큼 안에서 가장 가까운 곳을 고른다. */
const TAP_RADIUS_PX = 26;

interface Props {
  places: PlaceSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  center: { lat: number; lng: number };
  /** 선택한 장소의 주차장·따릉이·지하철. 없으면 그리지 않는다. */
  facilities?: Facility[];
  focusedKey?: string | null;
  onFocusFacility?: (key: string | null) => void;
  /** 시트가 지도 아래쪽을 덮는 높이(px). 화면 맞춤과 이동에서 이만큼을 피한다. */
  bottomInset?: number;
  forecast?: boolean;
  comparisonIds?: number[];
  resultCount?: number;
}

function markerElement(place: PlaceSummary, selected: boolean, forecast: boolean, pinned: boolean): HTMLElement {
  const token = markerCrowd(place, forecast);
  const button = document.createElement('button');
  button.type = 'button';
  const pinLabel = pinned ? ' · 비교 고정' : '';
  button.title = `${place.name} · ${token.label}${pinLabel}`;
  button.setAttribute('aria-label', `지도 표시: ${place.name} ${token.label}${pinLabel}`);
  const size = selected ? 26 : 18;
  button.style.cssText = [
    `width:${size}px`,
    `height:${size}px`,
    'border-radius:9999px',
    `background:${token.color}`,
    `border:2px solid ${selected ? 'var(--color-accent)' : 'var(--color-surface-raised)'}`,
    'cursor:pointer',
    'padding:0',
    'box-shadow:0 1px 4px rgba(0,0,0,0.25)',
    pinned ? 'outline:2px solid var(--color-accent);outline-offset:1px' : '',
    !forecast && place.freshness.status === 'unavailable' ? 'opacity:0.45' : '',
  ].join(';');
  return button;
}

function facilityElement(facility: Facility, focused: boolean): HTMLElement {
  const token = FACILITY_TOKENS[facility.kind];
  const wrapper = document.createElement('div');
  wrapper.style.cssText = 'display:flex;flex-direction:column;align-items:center;gap:2px';

  const button = document.createElement('button');
  button.type = 'button';
  button.title = `${token.label} · ${facility.name} · ${facility.detail}`;
  button.setAttribute('aria-label', `지도 표시: ${token.label} ${facility.name}`);
  const size = focused ? 18 : 11;
  button.style.cssText = [
    `width:${size}px`,
    `height:${size}px`,
    'border-radius:3px',
    `background:${token.color}`,
    `border:2px solid ${focused ? 'var(--color-ink)' : 'var(--color-surface-raised)'}`,
    'cursor:pointer',
    'padding:0',
    'box-shadow:0 1px 4px rgba(0,0,0,0.3)',
  ].join(';');
  wrapper.append(button);

  if (focused) {
    // 고른 것 하나에만 이름을 붙인다. 전부 붙이면 도심에서 서로 겹쳐 읽을 수 없다.
    const label = document.createElement('span');
    label.textContent = facility.name;
    label.style.cssText = [
      'max-width:180px',
      'white-space:nowrap',
      'overflow:hidden',
      'text-overflow:ellipsis',
      'font-size:11px',
      'font-weight:600',
      'padding:2px 6px',
      'border-radius:6px',
      'background:var(--color-surface-raised)',
      'color:var(--color-ink)',
      'border:1px solid var(--color-line)',
      'box-shadow:0 1px 4px rgba(0,0,0,0.2)',
      'pointer-events:none',
    ].join(';');
    wrapper.append(label);
  }
  return wrapper;
}

/** Kakao 지도 구현. 지도 SDK 의존은 이 파일 안에만 둔다. */
export function KakaoMapView({
  places,
  selectedId,
  onSelect,
  center,
  facilities = [],
  focusedKey = null,
  onFocusFacility,
  bottomInset = 0,
  forecast = false,
  comparisonIds = [],
  resultCount = places.length,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<KakaoMap | null>(null);
  const overlays = useRef<Map<number, KakaoOverlay>>(new Map());
  const facilityOverlays = useRef<Map<string, KakaoOverlay>>(new Map());
  const fitted = useRef(false);
  // 모바일에서는 목록 보기일 때 지도 칸이 display:none이다. Kakao는 생성 시점의 컨테이너
  // 크기를 기억하므로 숨겨진 채로 만들면 0x0으로 굳어 타일도 축척도 어긋난다.
  // 보일 때만 만들고, 다시 보일 때마다 크기를 재게 한다.
  const [visible, setVisible] = useState(false);
  const [width, setWidth] = useState(0);
  const [level, setLevel] = useState(KAKAO_FALLBACK_LEVEL);

  // 좁은 화면에서 멀리 볼 때만 주요 장소로 줄인다. 필터로 이미 짧아진 목록은 건드리지 않는다.
  const thinned =
    places.length > THIN_ABOVE_COUNT &&
    level >= THIN_FROM_LEVEL &&
    width > 0 &&
    width < THIN_UNDER_WIDTH;
  const shown = useMemo(
    () => (thinned ? places.filter((p) => p.tier === 1 || p.id === selectedId || comparisonIds.includes(p.id)) : places),
    [places, selectedId, thinned, comparisonIds],
  );

  // 지도 이벤트 핸들러는 한 번만 붙인다. 최신 값은 ref로 읽는다.
  const shownRef = useRef(shown);
  shownRef.current = shown;
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;
  const insetRef = useRef(bottomInset);
  insetRef.current = bottomInset;

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => {
      const box = entry.contentRect;
      setVisible(box.width > 0 && box.height > 0);
      setWidth(box.width);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!visible || !container.current || !window.kakao?.maps) return;
    if (map.current) {
      // 숨겼다 다시 켠 경우다. 크기만 다시 재게 한다. 범위를 또 맞추면
      // 사용자가 옮겨 둔 화면을 덮어쓴다.
      map.current.relayout();
      return;
    }
    map.current = new window.kakao.maps.Map(container.current, {
      center: new window.kakao.maps.LatLng(center.lat, center.lng),
      // Kakao의 level은 숫자가 클수록 멀어진다. 다른 지도의 zoom과 반대라
      // 지역 설정값을 그대로 쓰면 너무 멀리서 시작한다. 아래에서 장소 범위에 맞춘다.
      level: KAKAO_FALLBACK_LEVEL,
    });
  }, [visible, center.lat, center.lng]);

  // 처음 장소가 들어오면 모두 보이도록 화면을 맞춘다. 이후 사용자의 조작을 덮지 않는다.
  useEffect(() => {
    const maps = window.kakao?.maps;
    if (!maps || !map.current || !visible || fitted.current || places.length === 0) return;
    const bounds = new maps.LatLngBounds();
    for (const place of places) bounds.extend(new maps.LatLng(place.lat, place.lng));
    if (!bounds.isEmpty()) {
      // 시트가 덮는 아래쪽을 빼고 맞춰야 마커가 시트 뒤로 숨지 않는다.
      map.current.setBounds(bounds, 24, 24, bottomInset + 24, 24);
      fitted.current = true;
    }
    // bottomInset은 맞춤 시점의 값만 쓴다. 시트를 움직일 때마다 화면을 다시
    // 맞추면 사용자가 보던 곳이 계속 튄다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [places, visible]);

  useEffect(() => {
    const maps = window.kakao?.maps;
    if (!maps || !map.current || !visible) return;
    const current = overlays.current;
    const seen = new Set<number>();
    for (const place of shown) {
      seen.add(place.id);
      current.get(place.id)?.setMap(null);
      const pinned = comparisonIds.includes(place.id);
      const element = markerElement(place, place.id === selectedId, forecast, pinned);
      element.addEventListener('click', () => onSelect(place.id));
      const overlay = new maps.CustomOverlay({
        position: new maps.LatLng(place.lat, place.lng),
        content: element,
        zIndex: place.id === selectedId ? 10 : pinned ? 4 : 1,
      });
      overlay.setMap(map.current);
      current.set(place.id, overlay);
    }
    for (const [id, overlay] of current) {
      if (!seen.has(id)) {
        overlay.setMap(null);
        current.delete(id);
      }
    }
  }, [shown, selectedId, onSelect, visible, forecast, comparisonIds]);

  useEffect(() => {
    const maps = window.kakao?.maps;
    if (!maps || !map.current || !visible) return;
    const current = facilityOverlays.current;
    const seen = new Set<string>();
    for (const facility of facilities) {
      seen.add(facility.key);
      current.get(facility.key)?.setMap(null);
      const element = facilityElement(facility, facility.key === focusedKey);
      element.addEventListener('click', () => onFocusFacility?.(facility.key));
      const overlay = new maps.CustomOverlay({
        position: new maps.LatLng(facility.lat, facility.lng),
        content: element,
        // 고른 시설은 이름표가 붙으므로 아래쪽 기준으로 두어야 점 위에 뜬다.
        yAnchor: facility.key === focusedKey ? 1 : 0.5,
        zIndex: facility.key === focusedKey ? 20 : 5,
      });
      overlay.setMap(map.current);
      current.set(facility.key, overlay);
    }
    for (const [key, overlay] of current) {
      if (!seen.has(key)) {
        overlay.setMap(null);
        current.delete(key);
      }
    }
  }, [facilities, focusedKey, onFocusFacility, visible]);

  useEffect(() => {
    const maps = window.kakao?.maps;
    const instance = map.current;
    const element = container.current;
    if (!maps || !instance || !element || !visible) return;

    const syncLevel = () => setLevel(instance.getLevel());
    syncLevel();

    /**
     * 마커를 정확히 짚기는 어렵다. 특히 손가락으로는. 빈 곳을 눌러도 반경 안에서
     * 가장 가까운 장소를 고른다. 화면 거리로 재야 축척이 달라져도 감이 같다.
     */
    const pickNearest = (point: KakaoLatLng | undefined) => {
      if (!point) return null;
      const bounds = instance.getBounds();
      const sw = bounds.getSouthWest();
      const ne = bounds.getNorthEast();
      const spanLng = ne.getLng() - sw.getLng();
      const spanLat = ne.getLat() - sw.getLat();
      if (spanLng <= 0 || spanLat <= 0) return null;
      const pxPerLng = element.clientWidth / spanLng;
      const pxPerLat = element.clientHeight / spanLat;
      let best: { id: number; distance: number } | null = null;
      for (const place of shownRef.current) {
        const distance = Math.hypot(
          (place.lng - point.getLng()) * pxPerLng,
          (place.lat - point.getLat()) * pxPerLat,
        );
        if (!best || distance < best.distance) best = { id: place.id, distance };
      }
      return best && best.distance <= TAP_RADIUS_PX ? best.id : null;
    };

    const onClick = (event: KakaoMouseEvent) => {
      const id = pickNearest(event.latLng);
      if (id != null) onSelectRef.current(id);
    };

    maps.event.addListener(instance, 'zoom_changed', syncLevel);
    maps.event.addListener(instance, 'click', onClick);
    return () => {
      maps.event.removeListener(instance, 'zoom_changed', syncLevel);
      maps.event.removeListener(instance, 'click', onClick);
    };
  }, [visible]);

  useEffect(() => {
    const maps = window.kakao?.maps;
    const instance = map.current;
    if (!maps || !instance) return;
    // 서울 전역 축척에서는 옮기기만 해서는 어디를 가리키는지 알 수 없다. 함께 당긴다.
    // 이미 더 가까이 보고 있으면 건드리지 않는다. 사용자가 맞춰 둔 축척을 밀어내지 않기 위해서다.
    const move = (lat: number, lng: number, level: number) => {
      if (instance.getLevel() > level) instance.setLevel(level);
      // 시트가 아래를 덮고 있으면 중앙에 놓아도 가려진다. 그 절반만큼 위로 올린다.
      const element = container.current;
      const inset = insetRef.current;
      let shift = 0;
      if (element && inset > 0 && element.clientHeight > 0) {
        const bounds = instance.getBounds();
        const spanLat = bounds.getNorthEast().getLat() - bounds.getSouthWest().getLat();
        shift = (spanLat / element.clientHeight) * (inset / 2);
      }
      instance.panTo(new maps.LatLng(lat + shift, lng));
    };
    // 시설을 고르면 그쪽이 우선이다. 장소 중심으로 되돌리면 고른 것이 화면 밖으로 나간다.
    const facility = facilities.find((item) => item.key === focusedKey);
    if (facility) {
      move(facility.lat, facility.lng, FACILITY_LEVEL);
      return;
    }
    if (selectedId == null) return;
    const place = places.find((item) => item.id === selectedId);
    if (place) move(place.lat, place.lng, PLACE_LEVEL);
  }, [selectedId, places, focusedKey, facilities]);

  useEffect(() => {
    const overlaysRef = overlays.current;
    const facilityRef = facilityOverlays.current;
    return () => {
      for (const overlay of overlaysRef.values()) overlay.setMap(null);
      overlaysRef.clear();
      for (const overlay of facilityRef.values()) overlay.setMap(null);
      facilityRef.clear();
    };
  }, []);

  return (
    <div className="relative h-full w-full">
      <div ref={container} className="h-full w-full" />
      {(thinned || places.length > resultCount) && (
        <p className="pointer-events-none absolute inset-x-0 top-2 z-10 mx-auto w-fit rounded-full border border-line bg-surface/90 px-3 py-1 text-xs text-ink-muted shadow-sm">
          {places.length > resultCount ? `검색 ${resultCount}곳 · 지도 ${shown.length}곳` : `주요 ${shown.length}곳 표시`}
          {thinned && ` · 확대하면 ${places.length}곳 전부`}
        </p>
      )}
    </div>
  );
}
