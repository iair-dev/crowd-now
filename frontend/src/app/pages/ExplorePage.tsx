import { useRegions } from '@/api/queries';
import { ExploreView } from '@/features/explore/ExploreView';

export function ExplorePage() {
  const { data } = useRegions();
  const region = data?.items[0];
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">둘러보기</h1>
      <ExploreView region={region?.code ?? 'seoul'} />
      <p className="text-xs text-ink-muted md:hidden">
        출처 · {region?.attribution ?? '서울 열린데이터광장 · 서울시 실시간 도시데이터 · 서울시 문화행사 정보'}
      </p>
    </div>
  );
}
