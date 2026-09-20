/** oklch를 sRGB로 바꿔 WCAG 대비를 계산한다.
 *
 * 디자인 토큰을 oklch로 쓰는데, 접근성 검사 도구마다 oklch 지원이 달라
 * 실제와 다른 값을 보고하는 경우가 있다. 검증은 이 변환을 기준으로 한다.
 */

export type Oklch = [lightness: number, chroma: number, hue: number];
export type Rgb = [number, number, number];

export function oklchToRgb([L, C, hue]: Oklch): Rgb {
  const h = (hue * Math.PI) / 180;
  const a = C * Math.cos(h);
  const b = C * Math.sin(h);
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const linear: Rgb = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
  return linear.map((value) => {
    const clamped = Math.min(1, Math.max(0, value));
    return clamped <= 0.0031308 ? 12.92 * clamped : 1.055 * clamped ** (1 / 2.4) - 0.055;
  }) as Rgb;
}

export function relativeLuminance(rgb: Rgb): number {
  const [r, g, b] = rgb.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(foreground: Rgb, background: Rgb): number {
  const [high, low] = [relativeLuminance(foreground), relativeLuminance(background)].sort(
    (a, b) => b - a,
  );
  return (high + 0.05) / (low + 0.05);
}

/** 반투명 색을 불투명 배경 위에 올렸을 때의 최종 색. Tailwind의 bg-crowd-1/15 같은 표기용. */
export function over(foreground: Rgb, background: Rgb, alpha: number): Rgb {
  return foreground.map((value, index) => value * alpha + background[index] * (1 - alpha)) as Rgb;
}
