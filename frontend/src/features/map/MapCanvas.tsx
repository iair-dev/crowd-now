import { useEffect } from 'react';
import type { PlaceSummary } from '@/api/types';
import { useConfig } from '@/api/queries';
import type { Facility } from './facilities';
import { KakaoMapView } from './KakaoMapView';
import { PlotMap } from './PlotMap';
import { useKakaoLoader } from './useKakaoLoader';

interface Props {
  places: PlaceSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  center: { lat: number; lng: number };
  facilities?: Facility[];
  focusedKey?: string | null;
  onFocusFacility?: (key: string | null) => void;
  /** 시트가 지도 아래쪽을 덮는 높이(px). 화면 맞춤과 이동에서 이만큼을 피한다. */
  bottomInset?: number;
  forecast?: boolean;
  comparisonIds?: number[];
  resultCount?: number;
}

/**
 * 지도 표현을 한 곳으로 모은다. 상위 화면은 어떤 지도 구현을 쓰는지 알지 못하므로
 * 다른 SDK로 바꾸더라도 이 파일만 고치면 된다.
 */
export function MapCanvas(props: Props) {
  const { data: config } = useConfig();
  const appKey = config?.map.app_key?.trim();
  const state = useKakaoLoader(appKey || undefined);

  useEffect(() => {
    if (state === 'failed') {
      // 등록되지 않은 도메인에서는 SDK 응답이 차단된다(ERR_BLOCKED_BY_ORB).
      console.warn(
        `지도 SDK를 불러오지 못했습니다. Kakao Developers 앱의 플랫폼 도메인에 ${window.location.origin} 이(가) 등록되어 있는지 확인하세요.`,
      );
    }
  }, [state]);

  if (appKey && state === 'ready') return <KakaoMapView {...props} />;
  if (appKey && state === 'loading') {
    return (
      <div className="flex h-full items-center justify-center bg-surface-sunken text-sm text-ink-muted">
        지도를 불러오는 중입니다
      </div>
    );
  }
  return (
    <PlotMap
      places={props.places}
      selectedId={props.selectedId}
      onSelect={props.onSelect}
      forecast={props.forecast}
      bottomInset={props.bottomInset}
      comparisonIds={props.comparisonIds}
      resultCount={props.resultCount}
      reason={state === 'failed' ? 'load-failed' : 'no-key'}
    />
  );
}
