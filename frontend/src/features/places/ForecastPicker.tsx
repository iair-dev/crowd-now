import { forecastTime } from '@/lib/time';

interface Props {
  times: string[];
  selected: string | null;
  now: Date;
  onChange: (at: string | null) => void;
}

const button = 'min-h-11 whitespace-nowrap rounded-lg px-2 text-xs font-semibold aria-pressed:bg-accent aria-pressed:text-white dark:aria-pressed:text-surface';

export function ForecastPicker({ times, selected, now, onChange }: Props) {
  const upcoming = times.slice(0, 3);
  const later = times.slice(3);
  if (selected && !times.includes(selected)) later.unshift(selected);
  const isLater = selected !== null && later.includes(selected);

  return (
    <div className="flex items-center gap-0.5 rounded-xl bg-surface-sunken p-0.5" role="group" aria-label="혼잡도 비교 시각">
      <button type="button" className={button} aria-pressed={selected === null} onClick={() => onChange(null)}>
        최근 관측
      </button>
      {upcoming.map((at) => (
        <button key={at} type="button" className={button} aria-label={`${forecastTime(at, now)} 예상`}
          aria-pressed={selected === at} onClick={() => onChange(at)}>
          {forecastTime(at, now)}
        </button>
      ))}
      {later.length > 0 && (
        <select aria-label="다른 예상 시각" value={isLater ? selected : ''}
          onChange={(event) => onChange(event.target.value || null)}
          className={`ml-auto min-h-11 min-w-0 rounded-lg border border-line px-1 text-xs ${isLater ? 'border-accent text-accent' : ''}`}>
          <option value="">시간 선택</option>
          {later.map((at) => <option key={at} value={at}>{forecastTime(at, now)} 예상</option>)}
        </select>
      )}
    </div>
  );
}
