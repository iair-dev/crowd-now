/** tailwind.css의 색 토큰을 검증용으로 옮겨 적은 값.
 *
 * CSS가 단일 출처이고 이 파일은 대비 테스트를 위한 사본이다.
 * tailwind.css를 고치면 이 값도 함께 고쳐야 하며, 어긋나면 테스트가 알려준다.
 */
import type { Oklch } from '@/lib/color';

export const LIGHT_TOKENS = {
  surface: [0.99, 0.003, 260],
  surfaceRaised: [1, 0, 0],
  surfaceSunken: [0.96, 0.006, 260],
  ink: [0.25, 0.02, 260],
  inkMuted: [0.52, 0.02, 260],
  accent: [0.5, 0.16, 250],
  crowd1: [0.72, 0.15, 155],
  crowd2: [0.79, 0.15, 85],
  crowd3: [0.72, 0.17, 55],
  crowd4: [0.63, 0.21, 25],
  crowdNone: [0.72, 0.02, 260],
  crowd1Ink: [0.44, 0.12, 155],
  crowd2Ink: [0.44, 0.1, 85],
  crowd3Ink: [0.44, 0.14, 55],
  crowd4Ink: [0.44, 0.18, 25],
} satisfies Record<string, Oklch>;

export const DARK_TOKENS = {
  surface: [0.2, 0.015, 260],
  surfaceRaised: [0.25, 0.018, 260],
  surfaceSunken: [0.17, 0.014, 260],
  ink: [0.95, 0.008, 260],
  inkMuted: [0.72, 0.015, 260],
  accent: [0.72, 0.14, 250],
  crowd1: [0.7, 0.15, 155],
  crowd2: [0.78, 0.14, 85],
  crowd3: [0.72, 0.16, 55],
  crowd4: [0.68, 0.19, 25],
  crowdNone: [0.55, 0.02, 260],
  crowd1Ink: [0.86, 0.13, 155],
  crowd2Ink: [0.88, 0.12, 85],
  crowd3Ink: [0.85, 0.13, 55],
  crowd4Ink: [0.82, 0.13, 25],
} satisfies Record<string, Oklch>;

export type TokenName = keyof typeof LIGHT_TOKENS;
