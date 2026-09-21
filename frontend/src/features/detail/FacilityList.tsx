import { FACILITY_TOKENS, type Facility } from '@/features/map/facilities';

interface Props {
  items: Facility[];
  focusedKey?: string | null;
  onFocus?: (key: string) => void;
  /** 접으려는 기준 개수. 도심 장소는 주차장이 수십 곳이라 전부 펼치면 화면을 덮는다. */
  limit?: number;
}

/**
 * 좌표가 있는 시설을 누르면 지도에서 그 자리를 가리킨다.
 *
 * `onFocus`가 없으면(지도를 못 쓰는 대체 화면) 누를 수 없는 목록으로만 그린다.
 * 눌러도 아무 일도 일어나지 않는 버튼을 보여주지 않기 위해서다.
 */
export function FacilityList({ items, focusedKey, onFocus, limit = 5 }: Props) {
  if (items.length === 0) return null;
  const shown = items.slice(0, limit);

  return (
    <div>
      <ul className="space-y-1">
        {shown.map((item) => {
          const token = FACILITY_TOKENS[item.kind];
          const focused = item.key === focusedKey;
          const body = (
            <>
              <span
                aria-hidden
                className="mt-1 size-2.5 shrink-0 rounded-sm"
                style={{ background: token.color }}
              />
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium">{item.name}</span>
                <span className="block truncate text-xs text-ink-muted">{item.detail}</span>
              </span>
            </>
          );
          const shared = 'flex w-full items-start gap-2 rounded-lg px-2 py-1.5 text-left';
          return (
            <li key={item.key}>
              {onFocus ? (
                <button
                  type="button"
                  onClick={() => onFocus(item.key)}
                  aria-pressed={focused}
                  className={`${shared} ${
                    focused ? 'bg-accent/10 ring-1 ring-accent' : 'hover:bg-surface-sunken'
                  }`}
                >
                  {body}
                  <span className="ml-auto shrink-0 self-center text-xs text-ink-muted">
                    {focused ? '지도에 표시됨' : '지도에서 보기'}
                  </span>
                </button>
              ) : (
                <div className={shared}>{body}</div>
              )}
            </li>
          );
        })}
      </ul>
      {items.length > shown.length && (
        <p className="mt-2 px-2 text-xs text-ink-muted">
          이 밖에 {items.length - shown.length}곳이 지도에 함께 표시됩니다.
        </p>
      )}
    </div>
  );
}
