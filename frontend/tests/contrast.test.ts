import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { contrastRatio, oklchToRgb, over } from '@/lib/color';
import { DARK_TOKENS, LIGHT_TOKENS, type TokenName } from '@/styles/tokens';

const AA_TEXT = 4.5;

function ratio(tokens: Record<TokenName, readonly [number, number, number]>) {
  const rgb = (name: TokenName) => oklchToRgb([...tokens[name]] as [number, number, number]);
  return {
    plain: (fg: TokenName, bg: TokenName) => contrastRatio(rgb(fg), rgb(bg)),
    tinted: (fg: TokenName, tint: TokenName, bg: TokenName, alpha: number) =>
      contrastRatio(rgb(fg), over(rgb(tint), rgb(bg), alpha)),
  };
}

describe.each([
  ['라이트', LIGHT_TOKENS],
  ['다크', DARK_TOKENS],
])('%s 모드 색 대비 (WCAG 2.1 AA)', (_name, tokens) => {
  const check = ratio(tokens as Record<TokenName, readonly [number, number, number]>);

  it.each(['surface', 'surfaceRaised', 'surfaceSunken'] as TokenName[])(
    '본문 글자가 %s 위에서 읽힌다',
    (background) => {
      expect(check.plain('ink', background)).toBeGreaterThanOrEqual(AA_TEXT);
    },
  );

  it.each(['surface', 'surfaceRaised', 'surfaceSunken'] as TokenName[])(
    '보조 글자가 %s 위에서 읽힌다',
    (background) => {
      expect(check.plain('inkMuted', background)).toBeGreaterThanOrEqual(AA_TEXT);
    },
  );

  it.each([
    [1, 0.15],
    [2, 0.2],
    [3, 0.2],
    [4, 0.2],
  ])('혼잡도 %s단계 배지가 읽힌다', (level, alpha) => {
    const ink = `crowd${level}Ink` as TokenName;
    const fill = `crowd${level}` as TokenName;
    expect(check.tinted(ink, fill, 'surfaceRaised', alpha)).toBeGreaterThanOrEqual(AA_TEXT);
  });

  it('정보 없음 배지가 읽힌다', () => {
    expect(check.tinted('inkMuted', 'crowdNone', 'surfaceRaised', 0.15)).toBeGreaterThanOrEqual(
      AA_TEXT,
    );
  });

  it.each(['surface', 'surfaceRaised'] as TokenName[])(
    '강조 글자가 연한 강조 배경(%s 위) 에서도 읽힌다',
    (background) => {
      expect(check.tinted('accent', 'accent', background, 0.1)).toBeGreaterThanOrEqual(AA_TEXT);
    },
  );
});

describe('토큰 사본', () => {
  // tokens.ts는 tailwind.css의 사본이다. 한쪽만 고치면 화면과 검증이 어긋난다.
  // vitest는 frontend 디렉터리를 작업 경로로 쓴다. jsdom에서는 import.meta.url이 file 스킴이 아니다.
  const css = readFileSync(resolve(process.cwd(), 'src/styles/tailwind.css'), 'utf8');

  const declared = (name: string, scope: string) => {
    const section =
      scope === 'dark' ? css.slice(css.indexOf('prefers-color-scheme: dark')) : css.slice(0, css.indexOf('prefers-color-scheme: dark'));
    const match = section.match(new RegExp(`--color-${name}:\\s*oklch\\(([^)]+)\\)`));
    return match ? match[1].trim().split(/\s+/).map(Number) : null;
  };

  const cssName: Record<string, string> = {
    surfaceRaised: 'surface-raised',
    surfaceSunken: 'surface-sunken',
    inkMuted: 'ink-muted',
    crowdNone: 'crowd-none',
    crowd1Ink: 'crowd-1-ink',
    crowd2Ink: 'crowd-2-ink',
    crowd3Ink: 'crowd-3-ink',
    crowd4Ink: 'crowd-4-ink',
    crowd1: 'crowd-1',
    crowd2: 'crowd-2',
    crowd3: 'crowd-3',
    crowd4: 'crowd-4',
  };

  it.each([
    ['light', LIGHT_TOKENS],
    ['dark', DARK_TOKENS],
  ])('%s 토큰이 CSS와 같다', (scope, tokens) => {
    for (const [key, value] of Object.entries(tokens)) {
      const name = cssName[key] ?? key;
      const fromCss = declared(name, scope);
      // surfaceRaised의 라이트 값은 oklch(1 0 0)이라 위 정규식으로도 잡힌다.
      expect(fromCss, `${scope} --color-${name}`).not.toBeNull();
      expect(fromCss, `${scope} --color-${name}`).toEqual(value);
    }
  });
});
