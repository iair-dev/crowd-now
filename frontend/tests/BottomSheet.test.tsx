import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BottomSheet, type Snap } from '@/components/BottomSheet';

function sheetHeight(): number {
  const section = screen.getByTestId('sheet');
  return Number.parseInt(section.style.getPropertyValue('--sheet-h'), 10);
}

function renderSheet(snap: Snap, onSnapChange = vi.fn()) {
  render(
    <BottomSheet snap={snap} onSnapChange={onSnapChange} header={<p>요약</p>}>
      <p>본문</p>
    </BottomSheet>,
  );
  // role이 없는 section이라 테스트용 표식을 붙인다.
  screen.getByText('요약').closest('section')!.setAttribute('data-testid', 'sheet');
  return onSnapChange;
}

describe('바텀시트', () => {
  it('요약 단계에서는 지도를 가리지 않을 만큼만 올라온다', () => {
    renderSheet('peek');
    // jsdom 기본 창 높이는 768이다. 요약은 그와 무관한 고정 높이여야 한다.
    expect(sheetHeight()).toBeLessThan(window.innerHeight / 2);
  });

  it('단계를 올릴수록 높아진다', () => {
    const heights: number[] = [];
    for (const snap of ['peek', 'half', 'full'] as Snap[]) {
      const { unmount } = render(
        <BottomSheet snap={snap} onSnapChange={vi.fn()} header={<p>{snap}</p>}>
          <p>본문</p>
        </BottomSheet>,
      );
      const section = screen.getByText(snap).closest('section')!;
      heights.push(Number.parseInt(section.style.getPropertyValue('--sheet-h'), 10));
      unmount();
    }
    expect(heights[0]).toBeLessThan(heights[1]);
    expect(heights[1]).toBeLessThan(heights[2]);
  });

  it('손잡이를 누르면 요약과 절반 사이를 오간다', async () => {
    const user = userEvent.setup();
    const onSnapChange = renderSheet('peek');
    await user.click(screen.getByRole('button', { name: '자세히 보기' }));
    expect(onSnapChange).toHaveBeenCalledWith('half');
  });

  it('펼친 상태에서 손잡이를 누르면 지도를 다시 보여준다', async () => {
    const user = userEvent.setup();
    const onSnapChange = renderSheet('full');
    await user.click(screen.getByRole('button', { name: '지도 보기' }));
    expect(onSnapChange).toHaveBeenCalledWith('peek');
  });

  it('요약과 본문을 모두 그린다', () => {
    renderSheet('half');
    expect(screen.getByText('요약')).toBeInTheDocument();
    expect(screen.getByText('본문')).toBeInTheDocument();
  });
});
