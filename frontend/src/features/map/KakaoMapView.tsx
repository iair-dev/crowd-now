import { useEffect, useRef, useState } from 'react';
import type { PlaceSummary } from '@/api/types';
import { crowdToken } from '@/lib/crowd';
import { FACILITY_TOKENS, type Facility } from './facilities';
import type { KakaoMap, KakaoOverlay } from './useKakaoLoader';

/** 장소 범위를 계산하기 전에 쓰는 초기 축척. 서울 전역이 들어오는 값이다. */
const KAKAO_FALLBACK_LEVEL = 8;
/** Kakao의 level은 작을수록 가깝다. 장소를 고르면 동네가, 시설을 고르면 길이 보이게 당긴다. */
const PLACE_LEVEL = 6;
const FACILITY_LEVEL = 4;

interface Props {
  places: PlaceSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  center: { lat: number; lng: number };
  /** 선택한 장소의 주차장·따릉이·지하철. 없으면 그리지 않는다. */
  facilities?: Facility[];
  focusedKey?: string | null;
  onFocusFacility?: (key: string | null) => void;
}

function markerElement(place: PlaceSummary, selected: boolean): HTMLElement {
  const token = crowdToken(place.crowd.level);
  const button = document.createElement('button');
  button.type = 'button';
  button.title = `${place.name} · ${token.label}`;
  button.setAttribute('aria-label', `지도 표시: ${place.name} ${token.label}`);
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
    place.freshness.status === 'unavailable' ? 'opacity:0.45' : '',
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

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setVisible(width > 0 && height > 0);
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
      map.current.setBounds(bounds);
      fitted.current = true;
    }
  }, [places, visible]);

  useEffect(() => {
    const maps = window.kakao?.maps;
    if (!maps || !map.current || !visible) return;
    const current = overlays.current;
    const seen = new Set<number>();
    for (const place of places) {
      seen.add(place.id);
      current.get(place.id)?.setMap(null);
      const element = markerElement(place, place.id === selectedId);
      element.addEventListener('click', () => onSelect(place.id));
      const overlay = new maps.CustomOverlay({
        position: new maps.LatLng(place.lat, place.lng),
        content: element,
        zIndex: place.id === selectedId ? 10 : 1,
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
  }, [places, selectedId, onSelect, visible]);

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
    if (!maps || !instance) return;
    // 서울 전역 축척에서는 옮기기만 해서는 어디를 가리키는지 알 수 없다. 함께 당긴다.
    // 이미 더 가까이 보고 있으면 건드리지 않는다. 사용자가 맞춰 둔 축척을 밀어내지 않기 위해서다.
    const move = (lat: number, lng: number, level: number) => {
      if (instance.getLevel() > level) instance.setLevel(level);
      instance.panTo(new maps.LatLng(lat, lng));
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

  return <div ref={container} className="h-full w-full" />;
}
