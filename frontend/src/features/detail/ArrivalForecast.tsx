import type { PlaceDetail } from '@/api/types';
import { CrowdPill } from '@/components/CrowdPill';
import { forecastTime } from '@/lib/time';
import { Section } from './Section';

interface Props {
  data: PlaceDetail;
  forecastAt: string | null;
  now: Date;
}

export function ArrivalForecast({ data, forecastAt, now }: Props) {
  const future = now.getTime();
  const chosen = forecastAt ? Date.parse(forecastAt) : null;
  const crowd = new Map(data.forecasts.map((point) => [Date.parse(point.at), point.level]));
  const weather = new Map(
    (data.detail_freshness?.status === 'unavailable' ? [] : data.weather?.hourly ?? [])
      .flatMap((point) => point.at ? [[Date.parse(point.at), point] as const] : []),
  );
  const times = [...new Set([
    ...crowd.keys(), ...weather.keys(), ...(chosen === null ? [] : [chosen]),
  ])].filter((at) => at > future && at <= future + 12 * 3_600_000).sort((a, b) => a - b);
  if (times.length === 0) return null;

  return (
    <Section title="시간별 예상">
      <table className="w-full text-left text-xs">
        <thead className="text-ink-muted">
          <tr><th scope="col">시각</th><th scope="col">혼잡도</th><th scope="col">기온</th><th scope="col">강수 확률</th></tr>
        </thead>
        <tbody>
          {times.map((at) => {
            const current = at === chosen;
            const point = weather.get(at);
            return (
              <tr key={at} className={current ? 'bg-accent/10' : 'border-t border-line'}>
                <th scope="row" className="py-2 pl-1 font-medium" aria-current={current ? 'time' : undefined}>
                  {forecastTime(new Date(at).toISOString(), now)}
                  {current && <span className="block text-accent">선택</span>}
                </th>
                <td>{crowd.get(at) ? <CrowdPill level={crowd.get(at)} size="sm" showIcon={false} /> : '예상 없음'}</td>
                <td>{point?.temp != null ? `${point.temp}°C` : '—'}</td>
                <td>{point?.precip_chance != null ? `${point.precip_chance}%` : '—'}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {data.detail_freshness?.status === 'stale' && <p className="mt-2 text-xs text-ink-muted">날씨 갱신 지연</p>}
    </Section>
  );
}
