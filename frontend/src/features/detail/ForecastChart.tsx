import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { ForecastPoint } from '@/api/types';
import { crowdToken } from '@/lib/crowd';
import { hourLabel } from '@/lib/time';

const LEVEL_LABELS = ['', '여유', '보통', '약간 붐빔', '붐빔'];

export default function ForecastChart({ points }: { points: ForecastPoint[] }) {
  const data = points.map((point) => ({
    hour: hourLabel(point.at),
    level: point.level ?? 0,
    label: point.label ?? '정보 없음',
  }));

  return (
    <div className="h-44 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
          <XAxis
            dataKey="hour"
            tick={{ fontSize: 11, fill: 'var(--color-ink-muted)' }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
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
            cursor={{ fill: 'var(--color-surface-sunken)' }}
            contentStyle={{
              background: 'var(--color-surface-raised)',
              border: '1px solid var(--color-line)',
              borderRadius: 8,
              fontSize: 12,
              color: 'var(--color-ink)',
            }}
            formatter={(_value: unknown, _name: unknown, item: { payload?: { label?: string } }) => [
              item?.payload?.label ?? '',
              '예상',
            ]}
          />
          <Bar dataKey="level" radius={[4, 4, 0, 0]}>
            {data.map((entry, index) => (
              <Cell key={index} fill={crowdToken(entry.level).color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
