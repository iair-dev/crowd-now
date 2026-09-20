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
          {region?.attribution ?? '서울 열린데이터광장 · 서울시 실시간 도시데이터'}
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-semibold">갱신 주기</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
          <li>실시간 인구와 혼잡도는 출처에서 5분 단위로 갱신됩니다.</li>
          <li>이 서비스는 장소 중요도에 따라 5~30분 간격으로 수집합니다.</li>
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
          <li>수집이 늦어진 값은 &ldquo;지연&rdquo;으로 표시하고 정렬에서 뒤로 보냅니다.</li>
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
