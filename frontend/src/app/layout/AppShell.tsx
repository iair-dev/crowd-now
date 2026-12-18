import { NavLink, Outlet, useSearchParams } from 'react-router-dom';
import { useRegions } from '@/api/queries';
import { relativeTime } from '@/lib/time';
import { parseComparison } from '@/lib/url-state';

const NAV = [
  { to: '/', label: '지도', end: true },
  { to: '/rankings', label: '둘러보기', end: false },
  { to: '/about', label: '안내', end: false },
];

export function AppShell() {
  const { data } = useRegions();
  const region = data?.items[0];
  const [params] = useSearchParams();
  const comparison = parseComparison(params);
  const search = comparison.length ? new URLSearchParams({ compare: comparison.join(',') }).toString() : '';

  return (
    <div className="flex min-h-full flex-col">
      <header className="sticky top-0 z-30 border-b border-line bg-surface/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3">
          <NavLink to={{ pathname: '/', search }} className="text-base font-bold">
            지금 어디 갈까
          </NavLink>
          {region && (
            <span className="hidden text-xs text-ink-muted sm:inline">
              {region.name} {region.place_count}곳 · {relativeTime(region.freshness.observed_at)}
            </span>
          )}
          <nav className="ml-auto flex gap-1" aria-label="주요 메뉴">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={{ pathname: item.to, search }}
                end={item.end}
                className={({ isActive }) =>
                  `rounded-lg px-3 py-1.5 text-sm transition-colors ${
                    isActive ? 'bg-accent/10 text-accent' : 'text-ink-muted hover:text-ink'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-4">
        <Outlet />
      </main>

      {/* 모바일에서는 지도가 화면을 채우고 시트가 그 위를 덮는다. 아래 푸터는 닿을 수 없으므로
          출처 표기를 시트 안에서 따로 보여 준다(HomePage의 Attribution). */}
      <footer className="hidden border-t border-line px-4 py-4 text-center text-xs text-ink-muted md:block">
        출처: 서울 열린데이터광장 · 서울시 실시간 도시데이터 · 서울시 문화행사 정보
      </footer>
    </div>
  );
}
