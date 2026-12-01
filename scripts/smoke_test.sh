#!/usr/bin/env sh
set -eu
base_url="${BASE_URL:-http://127.0.0.1:8000}"
api_url="${API_BASE_URL:-$base_url}"
namespace="${KUBE_NAMESPACE:-idea-validator}"
if command -v kubectl >/dev/null 2>&1 && kubectl get namespace "$namespace" >/dev/null 2>&1; then
  for deployment in gateway profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops; do
    kubectl exec -n "$namespace" "deploy/$deployment" -- python -c \
      "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5)" >/dev/null
  done
  kubectl exec -n "$namespace" deploy/ui -- wget -q -O /dev/null http://127.0.0.1:8080/ready
fi

email="smoke-$(date +%s)-$$@example.test"
password="$(python -c 'import secrets; print(secrets.token_urlsafe(18))')"
curl --fail --silent --show-error -H 'Content-Type: application/json' \
  -d "{\"email\":\"$email\",\"password\":\"$password\"}" "$api_url/auth/register" >/dev/null
login="$(curl --fail --silent --show-error -H 'Content-Type: application/json' \
  -d "{\"email\":\"$email\",\"password\":\"$password\"}" "$api_url/auth/login")"
token="$(printf '%s' "$login" | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')"
curl --fail --silent --show-error -X PUT -H "Authorization: Bearer $token" \
  -H 'Content-Type: application/json' \
  -d '{"skills":["python"],"hours_per_week":10,"weeks_available":12,"team_size":1,"compute":"laptop","goal":"course_project","interests":["education"]}' \
  "$api_url/profile" >/dev/null
run="$(curl --fail --silent --show-error -H "Authorization: Bearer $token" \
  -H 'Content-Type: application/json' -d '{"idea":"A focused study planner for first-year students"}' "$api_url/validate")"
run_id="$(python -c 'import json,sys; print(json.load(sys.stdin)["run_id"])' <<EOF
$run
EOF
)"
curl --fail --silent --show-error -N --max-time 180 -H "Authorization: Bearer $token" \
  "$api_url/runs/$run_id/events" > /tmp/idea-generator-events.sse
curl --fail --silent --show-error -H "Authorization: Bearer $token" \
  "$api_url/runs/$run_id" | python -c 'import json,sys; result=json.load(sys.stdin); assert result["status"] == "complete", result; assert result["result"], result'
printf 'Register, login, profile, validate, SSE and verdict smoke flow passed.\n'
