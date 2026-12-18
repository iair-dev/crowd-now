import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { PlaceCard } from '@/features/places/PlaceCard';
import type { PlaceSummary } from '@/api/types';

function place(overrides: Partial<PlaceSummary> = {}): PlaceSummary {
  return {
    id: 1,
    external_code: 'POI009',
    name: '광화문·덕수궁',
    name_en: null,
    category: 'heritage',
    lat: 37.57,
    lng: 126.97,
    tier: 1,
    crowd: { level: 2, label: '보통', message: null, ppltn_min: 12000, ppltn_max: 14000 },
    summary: {
      temp: 21.4,
      sensible_temp: 20.9,
      pm10_level: '좋음',
      traffic_level: 2,
      parking_free: 118,
      event_count: 2,
    },
    freshness: {
      observed_at: new Date().toISOString(),
      collected_at: new Date().toISOString(),
      age_seconds: 120,
      status: 'fresh',
    },
    ...overrides,
  } as PlaceSummary;
}

describe('장소 카드', () => {
  it('이름과 관측 시각, 관측 단계와 예상 단계를 보여준다', () => {
    render(<PlaceCard place={place({ forecast: { at: '2026-12-18T13:00:00+09:00', level: 4 } })}
      selected={false} onSelect={() => {}} />);

    expect(screen.getByText('광화문·덕수궁')).toBeInTheDocument();
    expect(screen.getByText('보통')).toBeInTheDocument();
    expect(screen.getByText(/관측/)).toBeInTheDocument();
    expect(screen.getByText('붐빔')).toBeInTheDocument();
  });

  it('같은 요일·시간대 평소보다 한산할 때만 표시한다', () => {
    const quieter = { avg_level: 2.4, median_ppltn: 20000, relative: 'quieter' as const, sample_count: 8 };
    const { rerender } = render(<PlaceCard place={place({ baseline: quieter })} selected={false} onSelect={() => {}} />);
    expect(screen.getByText('평소보다 한산')).toBeInTheDocument();

    rerender(<PlaceCard place={place({ baseline: { ...quieter, relative: 'busier' } })} selected={false} onSelect={() => {}} />);
    expect(screen.queryByText('평소보다 한산')).not.toBeInTheDocument();

    rerender(
      <PlaceCard
        place={place({
          baseline: quieter,
          freshness: { observed_at: null, collected_at: null, age_seconds: null, status: 'unavailable' },
        })}
        selected={false}
        onSelect={() => {}}
      />,
    );
    expect(screen.queryByText('평소보다 한산')).not.toBeInTheDocument();
  });

  it('수집 대기 장소는 혼잡도 대신 안내를 보여준다', () => {
    render(
      <PlaceCard
        place={place({
          crowd: { level: null, label: null, message: null, ppltn_min: null, ppltn_max: null },
          freshness: { observed_at: null, collected_at: null, age_seconds: null, status: 'unavailable' },
        })}
        selected={false}
        onSelect={() => {}}
      />,
    );

    expect(screen.getByText('정보 없음')).toBeInTheDocument();
    expect(screen.getByText('수집 대기')).toBeInTheDocument();
  });

  it('지연된 값은 지연 표시를 붙인다', () => {
    render(
      <PlaceCard
        place={place({
          freshness: {
            observed_at: '2026-09-21T13:00:00+09:00',
            collected_at: '2026-09-21T13:00:00+09:00',
            age_seconds: 7200,
            status: 'stale',
          },
        })}
        selected={false}
        onSelect={() => {}}
      />,
    );

    expect(screen.getByText(/지연/)).toBeInTheDocument();
  });

  it('선택 상태를 접근성 속성으로 알린다', () => {
    const onSelect = vi.fn();
    render(<PlaceCard place={place()} selected onSelect={onSelect} />);
    const button = screen.getByRole('button', { pressed: true });

    fireEvent.click(button);

    expect(onSelect).toHaveBeenCalledWith(1);
  });
});
