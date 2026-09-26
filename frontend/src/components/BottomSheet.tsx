/**
 * 모바일에서 지도 위에 얹히는 바텀시트. 데스크톱에서는 평범한 카드로 돌아간다.
 *
 * 지도 앱의 기본 구조다. 지도는 늘 바닥에 깔려 있고, 목록과 상세가 그 위를
 * 덮는 정도만 달라진다. 마커를 누르면 요약만 보이는 높이로 열려 지도를 가리지
 * 않고, 끌어올리면 전체가 된다.
 */
import { useCallback, useEffect, useRef, useState } from 'react';

export type Snap = 'peek' | 'half' | 'full';

export const SNAPS: Snap[] = ['peek', 'half', 'full'];

/** 요약 한 줄과 손잡이가 들어가는 최소 높이. 나머지는 화면 비율로 잡는다. */
const PEEK_HEIGHT = 150;
const RATIOS: Record<Snap, number> = { peek: 0, half: 0.56, full: 0.88 };
/** 이보다 적게 움직이면 끌기가 아니라 탭으로 본다. */
const DRAG_THRESHOLD = 5;

export function sheetHeight(snap: Snap, viewport: number): number {
  return snap === 'peek' ? PEEK_HEIGHT : Math.round(viewport * RATIOS[snap]);
}

function nearestSnap(height: number, viewport: number): Snap {
  return SNAPS.reduce((best, snap) =>
    Math.abs(sheetHeight(snap, viewport) - height) < Math.abs(sheetHeight(best, viewport) - height)
      ? snap
      : best,
  );
}

export function useViewportHeight(): number {
  const [height, setHeight] = useState(() =>
    typeof window === 'undefined' ? 800 : window.innerHeight,
  );
  useEffect(() => {
    const update = () => setHeight(window.innerHeight);
    window.addEventListener('resize', update);
    return () => window.removeEventListener('resize', update);
  }, []);
  return height;
}

interface Props {
  snap: Snap;
  onSnapChange: (snap: Snap) => void;
  /** 요약 높이에서도 보이는 부분. 여기를 누르면 접었다 폈다 한다. */
  header: React.ReactNode;
  children: React.ReactNode;
  role?: string;
  label?: string;
}

export function BottomSheet({ snap, onSnapChange, header, children, role, label }: Props) {
  const viewport = useViewportHeight();
  const dragStart = useRef<{ y: number; height: number; moved: boolean } | null>(null);
  const [dragHeight, setDragHeight] = useState<number | null>(null);

  const height = dragHeight ?? sheetHeight(snap, viewport);

  const onPointerDown = useCallback(
    (event: React.PointerEvent) => {
      dragStart.current = { y: event.clientY, height: sheetHeight(snap, viewport), moved: false };
    },
    [snap, viewport],
  );

  const onPointerMove = useCallback(
    (event: React.PointerEvent) => {
      const start = dragStart.current;
      if (!start) return;
      const delta = event.clientY - start.y;
      // 손가락은 누를 때 몇 px씩 흔들린다. 그만큼은 끌기로 보지 않아야 탭이 살아 있다.
      if (!start.moved && Math.abs(delta) < DRAG_THRESHOLD) return;
      if (!start.moved) {
        start.moved = true;
        // 끌기가 시작된 뒤에야 포인터를 잡는다. 누르자마자 잡으면 click이
        // 손잡이 대신 잡은 요소로 가서 탭이 먹지 않는다.
        try {
          event.currentTarget.setPointerCapture(event.pointerId);
        } catch {
          /* 잡지 못해도 끌기는 동작한다 */
        }
      }
      // 위로 끌면 clientY가 줄고 시트는 커진다.
      const next = start.height - delta;
      setDragHeight(Math.min(sheetHeight('full', viewport), Math.max(PEEK_HEIGHT, next)));
    },
    [viewport],
  );

  const endDrag = useCallback(() => {
    if (dragStart.current?.moved && dragHeight != null) {
      onSnapChange(nearestSnap(dragHeight, viewport));
    }
    dragStart.current = null;
    setDragHeight(null);
  }, [dragHeight, onSnapChange, viewport]);

  const toggle = useCallback(
    () => onSnapChange(snap === 'peek' ? 'half' : 'peek'),
    [onSnapChange, snap],
  );

  return (
    <section
      role={role}
      aria-label={label}
      style={{ ['--sheet-h' as string]: `${height}px` }}
      className={`fixed inset-x-0 bottom-0 z-40 flex h-[var(--sheet-h)] flex-col rounded-t-2xl border border-line bg-surface shadow-2xl md:static md:z-auto md:h-auto md:rounded-none md:border-0 md:bg-transparent md:shadow-none ${
        dragHeight == null ? 'transition-[height] duration-200 ease-out' : ''
      }`}
    >
      {/* 끌기와 탭을 한 요소가 받는다. 손가락이 닿는 면이 넓어야 하므로
          보이는 막대보다 훨씬 큰 영역을 준다. */}
      <button
        type="button"
        onClick={toggle}
        aria-label={snap === 'peek' ? '자세히 보기' : '지도 보기'}
        className="w-full shrink-0 cursor-grab touch-none py-3 md:hidden"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={endDrag}
        onPointerCancel={endDrag}
      >
        <span className="mx-auto block h-1.5 w-10 rounded-full bg-line" />
      </button>
      <div className="shrink-0 px-4 pt-2 md:px-0 md:pt-0">{header}</div>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain md:overflow-visible">
        {children}
      </div>
    </section>
  );
}
