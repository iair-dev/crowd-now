import type { PlaceSummary } from '@/api/types';
import { useConfig } from '@/api/queries';
import { KakaoMapView } from './KakaoMapView';
import { PlotMap } from './PlotMap';
import { useKakaoLoader } from './useKakaoLoader';

interface Props {
  places: PlaceSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  center: { lat: number; lng: number };
  zoom: number;
}

/**
 * 지도 표현을 한 곳으로 모은다. 상위 화면은 어떤 지도 구현을 쓰는지 알지 못하므로
 * 다른 SDK로 바꾸더라도 이 파일만 고치면 된다.
 */
export function MapCanvas(props: Props) {
  const { data: config } = useConfig();
  const appKey = config?.map.app_key?.trim();
  const state = useKakaoLoader(appKey || undefined);

  if (appKey && state === 'ready') return <KakaoMapView {...props} />;
  if (appKey && state === 'loading') {
    return (
      <div className="flex h-full items-center justify-center bg-surface-sunken text-sm text-ink-muted">
        지도를 불러오는 중입니다
      </div>
    );
  }
  return <PlotMap places={props.places} selectedId={props.selectedId} onSelect={props.onSelect} />;
}
