import { useEffect, useState } from 'react';

type LoadState = 'idle' | 'loading' | 'ready' | 'failed';

declare global {
  interface Window {
    kakao?: {
      maps: {
        load: (callback: () => void) => void;
        Map: new (container: HTMLElement, options: Record<string, unknown>) => KakaoMap;
        LatLng: new (lat: number, lng: number) => KakaoLatLng;
        CustomOverlay: new (options: Record<string, unknown>) => KakaoOverlay;
        LatLngBounds: new () => KakaoBounds;
      };
    };
  }
}

export interface KakaoLatLng {
  getLat(): number;
  getLng(): number;
}
export interface KakaoBounds {
  extend(point: KakaoLatLng): void;
  isEmpty(): boolean;
}
export interface KakaoOverlay {
  setMap(map: KakaoMap | null): void;
  getContent(): HTMLElement;
}
export interface KakaoMap {
  setCenter(point: KakaoLatLng): void;
  /** 컨테이너 크기가 바뀐 뒤 지도에 새 크기를 다시 재게 한다. */
  relayout(): void;
  getLevel(): number;
  setLevel(level: number): void;
  setBounds(bounds: KakaoBounds): void;
  panTo(point: KakaoLatLng): void;
}

const SCRIPT_ID = 'kakao-maps-sdk';

/** 지도 SDK는 앱 키가 있을 때만 불러온다. 키가 없으면 화면은 좌표 플롯으로 대체된다. */
export function useKakaoLoader(appKey: string | undefined): LoadState {
  const [state, setState] = useState<LoadState>('idle');

  useEffect(() => {
    if (!appKey) {
      setState('idle');
      return;
    }
    if (window.kakao?.maps) {
      setState('ready');
      return;
    }
    setState('loading');
    const existing = document.getElementById(SCRIPT_ID) as HTMLScriptElement | null;
    const script = existing ?? document.createElement('script');
    const onLoad = () => window.kakao?.maps.load(() => setState('ready'));
    const onError = () => setState('failed');
    if (!existing) {
      script.id = SCRIPT_ID;
      script.async = true;
      script.src = `https://dapi.kakao.com/v2/maps/sdk.js?appkey=${appKey}&autoload=false`;
      document.head.appendChild(script);
    }
    script.addEventListener('load', onLoad);
    script.addEventListener('error', onError);
    return () => {
      script.removeEventListener('load', onLoad);
      script.removeEventListener('error', onError);
    };
  }, [appKey]);

  return state;
}
