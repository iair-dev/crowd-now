#!/usr/bin/env bash
# crowd-now 시크릿을 봉인해 k8s/sealed-secret.yaml 로 씁니다.
#
# 값은 화면에 보이지 않게 입력받아 파이프로만 흘립니다. 평문은 파일에도,
# 셸 히스토리에도 남지 않습니다. 만들어진 파일은 암호화돼 있어 git에 커밋해도
# 됩니다. 복호화는 클러스터의 sealed-secrets 컨트롤러만 할 수 있습니다.
#
#   ./scripts/seal-secret.sh
#
# 필요한 것: python3, kubectl(클러스터 접근), kubeseal
set -euo pipefail

cd "$(dirname "$0")/.."
NS=crowd
NAME=crowd-now
OUT=k8s/sealed-secret.yaml

command -v python3 >/dev/null || { echo "python3가 필요합니다."; exit 1; }
command -v kubeseal >/dev/null || {
  echo "kubeseal이 필요합니다: https://github.com/bitnami-labs/sealed-secrets/releases"; exit 1; }
if [ -z "${KUBECONFIG:-}" ] && [ -f "$HOME/.kube/config-production" ]; then
  export KUBECONFIG="$HOME/.kube/config-production"
fi
kubectl cluster-info >/dev/null 2>&1 || {
  echo "클러스터에 닿지 않습니다. Tailscale 연결과 kubeconfig를 확인하세요:"
  echo "  export KUBECONFIG=~/.kube/config-production"; exit 1; }
kubectl -n kube-system get deploy sealed-secrets-controller >/dev/null 2>&1 || {
  echo "클러스터에 sealed-secrets 컨트롤러가 없습니다."
  echo "  /workspace/infra/oracle/k3s/sealed-secrets/README.md 참고"; exit 1; }

# 터미널 이스케이프 시퀀스와 제어문자를 걷어내고 앞뒤 공백을 자릅니다.
# 가려진 입력은 화면에 안 보여서 이런 쓰레기가 섞여도 알아챌 수 없습니다.
clean() {
  printf '%s' "$1" \
    | sed -e 's/\x1b\[[0-9;?]*[a-zA-Z~]//g' \
    | tr -d '[:cntrl:]' \
    | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

ask() {  # ask <변수명> <설명> [hidden]
  local -n dest="$1"
  local again
  while :; do
    if [ "${3:-}" = hidden ]; then
      read -rsp "$2: " dest; echo
      dest=$(clean "$dest")
      read -rsp "$2 (확인): " again; echo
      if [ "$dest" != "$(clean "$again")" ]; then
        echo "    두 번 입력한 값이 다릅니다. 다시 입력하세요."; continue
      fi
    else
      read -rp "$2: " dest
      dest=$(clean "$dest")
    fi
    [ -n "$dest" ] || { echo "    값이 비었습니다. 다시 입력하세요."; continue; }
    # 값은 보여주지 않고 길이만 알려 줍니다. 잘못 붙여넣었는지 여기서 걸러집니다.
    echo "    ${#dest}자"
    break
  done
}

echo "서울 열린데이터광장 — 마이페이지 → 인증키 관리"
ask SEOUL_OPENAPI_KEY "  인증키" hidden
echo
echo "Kakao Developers — 앱 설정 → 앱 키 → JavaScript 키"
echo "  (브라우저에 노출되는 값입니다. 실제 보호는 플랫폼 도메인 등록이 합니다.)"
ask KAKAO_MAP_APP_KEY "  JavaScript 키"
echo
echo "관리 API 토큰 — /api/v1/admin/* 호출에 씁니다. 비워 두면 자동 생성합니다."
read -rp "  직접 입력하려면 값을, 아니면 엔터: " ADMIN_INPUT
ADMIN_SECRET=$(clean "${ADMIN_INPUT:-}")
if [ -z "$ADMIN_SECRET" ]; then
  ADMIN_SECRET=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
  echo "    자동 생성했습니다(${#ADMIN_SECRET}자). 값이 필요하면 배포 후 클러스터에서 읽으세요:"
  echo "    kubectl -n $NS get secret $NAME -o jsonpath='{.data.ADMIN_SECRET}' | base64 -d"
fi

kubectl create secret generic "$NAME" --namespace "$NS" --dry-run=client -o yaml \
  --from-literal=SEOUL_OPENAPI_KEY="$SEOUL_OPENAPI_KEY" \
  --from-literal=KAKAO_MAP_APP_KEY="$KAKAO_MAP_APP_KEY" \
  --from-literal=ADMIN_SECRET="$ADMIN_SECRET" \
  | kubeseal --format yaml > "$OUT"

echo
echo "[+] $OUT 생성 완료. 평문은 어디에도 저장하지 않았습니다."
echo
echo "    git add $OUT && git commit -m 'chore: 시크릿 봉인' && git push"
