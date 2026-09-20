#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fixture_dir="${project_dir}/backend/providers/seoul/fixtures"
api_key="${SEOUL_OPENAPI_KEY:-sample}"
place="${1:-POI009}"

mkdir -p "${fixture_dir}"

encoded_place="$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "${place}")"
for service in citydata_ppltn citydata; do
  name="light"
  if [[ "${service}" == "citydata" ]]; then
    name="full"
  fi
  output="${fixture_dir}/${name}.json"
  curl --fail --silent --show-error \
    "http://openapi.seoul.go.kr:8088/${api_key}/json/${service}/1/5/${encoded_place}" \
    --output "${output}"
  python3 -m json.tool "${output}" >/dev/null
  echo "저장: ${output}"
done
