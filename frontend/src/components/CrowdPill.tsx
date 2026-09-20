import { crowdToken } from '@/lib/crowd';

interface Props {
  level?: number | null;
  size?: 'sm' | 'md';
  showIcon?: boolean;
}

/** 혼잡도 표시. 색만으로 구분하지 않도록 아이콘과 라벨을 함께 보여준다. */
export function CrowdPill({ level, size = 'md', showIcon = true }: Props) {
  const token = crowdToken(level);
  const padding = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm';
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-medium ${padding} ${token.bg} ${token.text}`}
    >
      {showIcon && (
        <span aria-hidden="true" style={{ color: token.color }}>
          {token.icon}
        </span>
      )}
      {token.label}
    </span>
  );
}
