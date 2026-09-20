import { useRegions } from '@/api/queries';
import { RankingsView } from '@/features/rankings/RankingsView';

export function RankingsPage() {
  const { data } = useRegions();
  const region = data?.items[0]?.code ?? 'seoul';
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">지금 랭킹</h1>
      <RankingsView region={region} />
    </div>
  );
}
