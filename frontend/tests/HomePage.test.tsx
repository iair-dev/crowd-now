import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryRouter } from 'react-router-dom';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AppShell } from '@/app/layout/AppShell';
import { HomePage } from '@/app/pages/HomePage';
import { ExplorePage } from '@/app/pages/ExplorePage';

const now = new Date().toISOString();
const arrival = new Date(Math.ceil(Date.now() / 3_600_000) * 3_600_000 + 3_600_000)
  .toISOString().replace('.000Z', 'Z');

const fresh = { observed_at: now, collected_at: now, age_seconds: 60, status: 'fresh' };

const region = {
  code: 'seoul',
  name: '서울',
  name_en: 'Seoul',
  center: { lat: 37.5665, lng: 126.978 },
  default_zoom: 11,
  capabilities: ['crowd', 'forecast', 'weather', 'events'],
  attribution: '서울 열린데이터광장 · 서울시 실시간 도시데이터',
  place_count: 4,
  freshness: fresh,
};

const firstPlaces = [
  {
    id: 1,
    external_code: 'POI009',
    name: '광화문·덕수궁',
    name_en: null,
    category: 'heritage',
    lat: 37.57,
    lng: 126.97,
    tier: 1,
    crowd: { level: 1, label: '여유', message: null, ppltn_min: 8500, ppltn_max: 9000 },
    summary: { temp: 21, sensible_temp: 20, pm10_level: '좋음', traffic_level: 1, parking_free: 30, event_count: 1 },
    freshness: fresh,
  },
  {
    id: 2,
    external_code: 'POI014',
    name: '강남역',
    name_en: null,
    category: 'dense_area',
    lat: 37.49,
    lng: 127.02,
    tier: 1,
    crowd: { level: 4, label: '붐빔', message: null, ppltn_min: 40000, ppltn_max: 42000 },
    summary: { temp: 21, sensible_temp: 20, pm10_level: '보통', traffic_level: 3, parking_free: null, event_count: 0 },
    freshness: fresh,
  },
];

const places = [
  ...firstPlaces,
  { ...firstPlaces[0], id: 3, name: '서울숲공원', crowd: { level: 2 } },
  { ...firstPlaces[0], id: 4, name: '남산공원', crowd: { level: 3 } },
];

const detail = {
  place: {
    id: 1,
    region: 'seoul',
    external_code: 'POI009',
    name: '광화문·덕수궁',
    name_en: null,
    category: 'heritage',
    lat: 37.57,
    lng: 126.97,
    tier: 1,
  },
  crowd: { level: 1, label: '여유', message: '도보 이동이 자유로워요', ppltn_min: 8500, ppltn_max: 9000 },
  freshness: fresh,
  demographics: { male_rate: 54.4, female_rate: 45.6, age_rates: {}, resident_rate: 31.9, non_resident_rate: 68.1, replaced: false },
  forecasts: [{ at: arrival, level: 2, label: '보통', ppltn_min: 9000, ppltn_max: 9500 }],
  baseline: null,
  weather: { temp: 21.5, sensible_temp: 20.8, humidity: 60, precip_type: '없음', uv_level: '낮음', hourly: [] },
  air: { pm10: 21, pm10_level: '좋음', pm25: 12, pm25_level: '좋음' },
  traffic: { level: 2, label: '서행', avg_speed_kmh: 21 },
  parking: { realtime_count: 1, total_capacity: 100, total_occupied: 60, lots: [{ realtime: true, name: '공영', capacity: 100, occupied: 60 }] },
  transit: { subway: [], bus: [] },
  bike: { total_parked: 12, stations: [] },
  events: [{ external_key: 'festival', name: '광화문 문화행사', period_text: '2026-09-19~2026-09-21', venue: '광화문광장', is_free: true, url: null, thumbnail_url: null, starts_on: null, ends_on: null, lat: null, lng: null,
    hours: '(일-목) 17:30~22:00', fee: null, category: '축제-문화/예술' }],
  detail_freshness: fresh,
  attribution: '서울 열린데이터광장 · 서울시 실시간 도시데이터',
};

const explore = {
  today: '2026-12-18',
  weekend_start: '2026-12-19',
  weekend_end: '2026-12-20',
  starting_today: [{ ...detail.events[0], place_id: 1, place_name: '광화문·덕수궁',
    starts_on: '2026-12-18', ends_on: '2026-12-20' }],
  ending_this_weekend: [],
  free_today: [],
};

function respond(url: string) {
  if (url.includes('/config')) {
    return { map: { provider: 'kakao', app_key: '' }, default_region: 'seoul', refresh_interval_seconds: 60, features: { sse: false, baseline: false } };
  }
  if (url.includes('/regions/seoul/events')) return explore;
  if (url.includes('/regions/seoul/places')) {
    const params = new URL(url, 'http://test').searchParams;
    const level = params.get('crowd_level');
    const search = params.get('q') ?? '';
    const time = params.get('forecast_at');
    const available = places.map((place) => ({
      ...place, forecast: place.id === 3 ? null : { at: arrival, level: 5 - place.id },
    }));
    const items = available.filter((place) => place.name.includes(search)
      && (!level || level.split(',').includes(String(time ? place.forecast?.level : place.crowd.level))));
    if (time) items.sort((a, b) => (a.forecast?.level ?? 99) - (b.forecast?.level ?? 99));
    const comparison = (params.get('compare') ?? '').split(',').flatMap((id) =>
      available.filter((place) => place.id === Number(id)));
    return { region: 'seoul', generated_at: now, total: items.length,
      items, comparison, forecast_at: arrival, forecast_times: [arrival] };
  }
  if (url.includes('/regions')) return { items: [region] };
  if (url.includes('/history')) return { place_id: 1, from_at: now, to_at: now, step: 'raw', points: [] };
  if (url.match(/\/places\/\d+$/)) return detail;
  throw new Error(`알 수 없는 경로: ${url}`);
}

function renderApp(initial = '/') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const router = createMemoryRouter(
    [
      {
        path: '/',
        element: <AppShell />,
        children: [
          { index: true, element: <HomePage /> },
          { path: 'places/:placeId', element: <HomePage /> },
          { path: 'rankings', element: <ExplorePage /> },
        ],
      },
    ],
    { initialEntries: [initial] },
  );
  return render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === 'string' ? input : input.toString();
      return new Response(JSON.stringify(respond(url)), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    }),
  );
  // jsdom에는 ResizeObserver가 없어 차트가 예외를 던진다.
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('홈 화면', () => {
  it('목록과 지도, 헤더 정보를 보여준다', async () => {
    renderApp();

    expect(await screen.findByText('광화문·덕수궁')).toBeInTheDocument();
    expect(screen.getByText('강남역')).toBeInTheDocument();
    expect(screen.getByText('4곳')).toBeInTheDocument();
    // 지도 키가 없으면 좌표 플롯으로 대체된다.
    expect(screen.getByText(/좌표 분포로 표시/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /지도 표시: 광화문·덕수궁/ })).toBeInTheDocument();
  });

  it('장소를 고르면 상세가 열린다', async () => {
    const user = userEvent.setup();
    renderApp();
    const list = await screen.findByRole('list', { name: '장소 목록' });
    await user.click(within(list).getByRole('button', { name: /광화문·덕수궁.*관측/ }));

    const panel = await screen.findByRole('dialog', { name: '장소 상세' });
    expect(panel).toBeInTheDocument();
    await waitFor(() => expect(within(panel).getByText('도보 이동이 자유로워요')).toBeInTheDocument());
    expect(within(panel).getByText('광화문 문화행사')).toBeInTheDocument();
    expect(within(panel).getByText(/출처:/)).toBeInTheDocument();
  });

  it('주소로 바로 상세를 열 수 있다', async () => {
    renderApp('/places/1');

    expect(await screen.findByRole('dialog', { name: '장소 상세' })).toBeInTheDocument();
  });

  it('지도에서 고르면 상세가 지도를 가리지 않는 높이로 열린다', async () => {
    const user = userEvent.setup();
    renderApp();
    await screen.findByText('광화문·덕수궁');

    // 지도 마커에서 고른 경우다. 목록에서 고르는 것과 시트 높이가 달라야 한다.
    await user.click(screen.getByRole('button', { name: /지도 표시: 광화문·덕수궁/ }));

    const panel = await screen.findByRole('dialog', { name: '장소 상세' });
    // 요약 줄은 시트를 내려도 남는다. 이름과 혼잡도가 여기에 있어야 한다.
    await waitFor(() => expect(within(panel).getByText('광화문·덕수궁')).toBeInTheDocument());
    expect(within(panel).getByRole('button', { name: '상세 닫기' })).toBeInTheDocument();
    expect(Number.parseInt(panel.style.getPropertyValue('--sheet-h'), 10)).toBeLessThan(
      window.innerHeight / 2,
    );
  });

  it('상세를 닫으면 목록으로 돌아간다', async () => {
    const user = userEvent.setup();
    renderApp('/places/1');
    const panel = await screen.findByRole('dialog', { name: '장소 상세' });

    await user.click(within(panel).getByRole('button', { name: '상세 닫기' }));

    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: '장소 상세' })).not.toBeInTheDocument(),
    );
    expect(await screen.findByRole('list', { name: '장소 목록' })).toBeInTheDocument();
  });

  it('혼잡도 필터가 목록을 줄인다', async () => {
    const user = userEvent.setup();
    renderApp();
    await screen.findByText('광화문·덕수궁');

    await user.click(screen.getByRole('button', { name: '필터' }));
    const filters = screen.getByRole('group', { name: '혼잡도 필터' });
    await user.click(within(filters).getByRole('button', { name: '붐빔' }));

    await waitFor(() => expect(screen.queryByText('광화문·덕수궁')).not.toBeInTheDocument());
    expect(screen.getByText('강남역')).toBeInTheDocument();
  });
});

describe('둘러보기', () => {
  it('기존 주소에서 행사 상세를 열고 같은 목록으로 돌아간다', async () => {
    const user = userEvent.setup();
    renderApp('/rankings');
    const start = await screen.findByRole('region', { name: '오늘 시작' });
    expect(within(start).getByText('(일-목) 17:30~22:00')).toBeInTheDocument();
    await user.click(within(start).getByRole('link', { name: /광화문 문화행사/ }));
    const panel = await screen.findByRole('dialog', { name: '장소 상세' });
    expect(await within(panel).findByText('선택한 행사')).toBeInTheDocument();
    expect(within(panel).getByText('운영 시간 (일-목) 17:30~22:00')).toBeInTheDocument();
    expect(within(panel).getByText('시간별 예상')).toBeInTheDocument();
    await user.click(within(panel).getByRole('button', { name: '상세 닫기' }));
    expect(await screen.findByRole('region', { name: '오늘 시작' })).toBeInTheDocument();
  });

  it('혼잡도별로 장소를 묶는다', async () => {
    const user = userEvent.setup();
    renderApp('/rankings');
    await user.click(screen.getByRole('button', { name: '붐비는 곳' }));
    const crowded = await screen.findByRole('region', { name: '붐빔' });
    const moderate = await screen.findByRole('region', { name: '약간 붐빔' });
    expect(within(crowded).getByText('강남역')).toBeInTheDocument();
    expect(within(moderate).getByText('남산공원')).toBeInTheDocument();
  });
});

describe('장소 고정 비교', () => {
  it('검색 중에도 선택을 유지하고 시간 변경 전후에 같은 순서로 최대 3곳을 비교한다', async () => {
    const user = userEvent.setup();
    renderApp();
    await user.click(await screen.findByRole('button', { name: '강남역 비교 고정' }));
    await user.click(await screen.findByRole('button', { name: '서울숲공원 비교 고정' }));
    const search = screen.getByRole('searchbox', { name: '장소 검색' });
    await user.type(search, '광화문');
    await user.click(await screen.findByRole('button', { name: '광화문·덕수궁 비교 고정' }));
    await user.clear(search);
    expect(await screen.findByRole('button', { name: '남산공원 비교 고정' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: '선택한 곳만' }));
    const list = await screen.findByRole('list', { name: '고정 비교 장소' });
    const order = () => within(list).getAllByRole('button', { name: /비교 해제/ }).map((button) => button.getAttribute('aria-label'));
    const expected = ['강남역 비교 해제', '서울숲공원 비교 해제', '광화문·덕수궁 비교 해제'];
    expect(order()).toEqual(expected);
    await user.click(screen.getByRole('button', { name: /시 예상/ }));
    await waitFor(() => expect(within(list).getByText('약간 붐빔')).toBeInTheDocument());
    expect(order()).toEqual(expected);
    expect(screen.getByRole('button', { name: /지도 표시: 서울숲공원 예상 없음 · 비교 고정/ })).toBeInTheDocument();
    await user.click(within(list).getByRole('button', { name: '서울숲공원 비교 해제' }));
    await waitFor(() => expect(order()).toEqual([expected[0], expected[2]]));
  });
});
