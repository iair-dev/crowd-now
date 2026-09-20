import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { HistoryPoint } from '@/api/types';
import { clockTime } from '@/lib/time';

const LEVEL_LABELS = ['', '여유', '보통', '약간 붐빔', '붐빔'];

export default function HistoryChart({ points }: { points: HistoryPoint[] }) {
  const data = points.map((point) => ({
    at: clockTime(point.at),
    level: point.level ?? 0,
  }));

  return (
    <div className="h-36 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id="history-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--color-accent)" stopOpacity={0.35} />
              <stop offset="100%" stopColor="var(--color-accent)" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <XAxis
            dataKey="at"
            tick={{ fontSize: 11, fill: 'var(--color-ink-muted)' }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
            minTickGap={40}
          />
          <YAxis
            domain={[0, 4]}
            ticks={[1, 2, 3, 4]}
            tickFormatter={(value: number) => LEVEL_LABELS[value] ?? ''}
            tick={{ fontSize: 10, fill: 'var(--color-ink-muted)' }}
            tickLine={false}
            axisLine={false}
            width={62}
          />
          <Tooltip
            contentStyle={{
              background: 'var(--color-surface-raised)',
              border: '1px solid var(--color-line)',
              borderRadius: 8,
              fontSize: 12,
              color: 'var(--color-ink)',
            }}
            formatter={(value: unknown) => [LEVEL_LABELS[Number(value)] ?? '정보 없음', '혼잡도']}
          />
          <Area
            type="monotone"
            dataKey="level"
            stroke="var(--color-accent)"
            strokeWidth={2}
            fill="url(#history-fill)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
