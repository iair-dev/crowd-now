import { useRegions } from '@/api/queries';

export function AboutPage() {
  const { data } = useRegions();
  const region = data?.items[0];

  return (
    <article className="mx-auto max-w-2xl space-y-6 py-2">
      <header>
        <h1 className="text-xl font-bold">이 서비스에 대하여</h1>
        <p className="mt-2 text-sm text-ink-muted">
          서울시가 공개하는 실시간 도시데이터를 모아 장소별 혼잡도를 한 화면에서 비교합니다.
        </p>
      </header>

      <section className="space-y-2">
        <h2 className="font-semibold">데이터 출처</h2>
        <p className="text-sm text-ink-muted">
          {region?.attribution ?? '서울 열린데이터광장 · 서울시 실시간 도시데이터 · 서울시 문화행사 정보'}
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-semibold">갱신 주기</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
          <li>실시간 인구와 혼잡도는 출처에서 5분 단위로 갱신됩니다.</li>
          <li>
            다만 출처가 값을 공개하기까지 <strong>30분쯤 걸립니다.</strong> 화면의 &ldquo;N분 전&rdquo;은
            관측 시각 기준이라 이 지연이 포함됩니다. 더 자주 받아와도 줄지 않는 시간입니다.
          </li>
          <li>이 서비스는 장소 중요도에 따라 5~15분 간격으로 121곳 전부를 수집합니다.</li>
          <li>열차 도착 정보만은 화면을 열 때 따로 받아 오며 30초마다 새로 고칩니다.</li>
          <li>날씨, 도로, 주차, 대중교통은 수집 시점이 항목마다 다를 수 있어 따로 표시합니다.</li>
          <li>화면은 60초마다 최신값을 다시 확인합니다.</li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-semibold">숫자를 읽을 때</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
          <li>인구는 통신 데이터 기반 <strong>추정 범위</strong>이며 실제 인원수가 아닙니다.</li>
          <li>혼잡도 4단계는 출처가 제공하는 값을 그대로 사용합니다.</li>
          <li>주차장은 실시간 잔여를 제공하는 곳만 합계에 넣습니다.</li>
          <li>
            수집이 주기의 두 배를 넘겨 끊기면 &ldquo;지연&rdquo;으로 표시하고 정렬에서 뒤로 보냅니다.
            출처의 공개 지연은 여기에 포함하지 않습니다.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-semibold">개인정보</h2>
        <p className="text-sm text-ink-muted">
          이 서비스는 이용자의 위치를 서버로 보내지 않고, 개인정보를 수집하지 않습니다.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-semibold">면책</h2>
        <p className="text-sm text-ink-muted">
          공공데이터를 가공해 제공하며 정확성을 보장하지 않습니다. 현장 상황과 다를 수 있으니
          참고 자료로만 활용하세요.
        </p>
      </section>
    </article>
  );
}
