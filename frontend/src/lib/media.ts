import { useEffect, useState } from 'react';

/**
 * CSS 중단점과 같은 기준을 자바스크립트에서도 써야 할 때. 지도 여백 계산에 쓴다.
 *
 * matchMedia가 없는 환경(jsdom 등)에서는 조용히 false를 돌려준다. 화면 크기를
 * 모르면 좁은 쪽으로 보는 편이 안전하다.
 */
export function useMediaQuery(query: string): boolean {
  const supported = typeof window !== 'undefined' && typeof window.matchMedia === 'function';
  const [matches, setMatches] = useState(() => (supported ? window.matchMedia(query).matches : false));

  useEffect(() => {
    if (!supported) return;
    const list = window.matchMedia(query);
    const update = () => setMatches(list.matches);
    update();
    list.addEventListener('change', update);
    return () => list.removeEventListener('change', update);
  }, [query, supported]);

  return matches;
}

/** Tailwind의 md 중단점. 이 위로는 지도와 목록이 나란히 놓인다. */
export const DESKTOP_QUERY = '(min-width: 768px)';
