#!/usr/bin/env bash
# Check that a running copy of the site serves its pages with the expected status codes and headers.
#
#   ./scripts/smoke_test.sh http://127.0.0.1:8080       # a local container
#   ./scripts/smoke_test.sh https://agiantbunny.com     # the live site
#   ./scripts/smoke_test.sh https://agiantbunny.com https://mhsb.me https://www.mhsb.me
#
# Every URL after the first is another address of the site. The script checks that each one redirects to
# the same path on the first URL.
#
# CI runs this script against the built image before a deploy and against the live site after one.
set -euo pipefail

BASE="${1:?usage: smoke_test.sh <base-url>}"
BASE="${BASE%/}"
shift
failures=0

fail() {
  echo "FAIL  $*"
  failures=$((failures + 1))
}

# expect_status <path> <status>
expect_status() {
  local path="$1" want="$2" got
  got="$(curl -sS -o /dev/null --max-time 30 -w '%{http_code}' "$BASE$path" || true)"
  if [[ "$got" == "$want" ]]; then echo "ok    $path -> $got"; else fail "$path -> $got, expected $want"; fi
}

# expect_header <path> <header-name> <text the header value must contain>
expect_header() {
  local path="$1" name="$2" want="$3" value
  # awk reads every header line and prints the first match, so curl never writes into a closed pipe.
  value="$(curl -sS -o /dev/null --max-time 30 -D - "$BASE$path" | tr -d '\r' \
    | awk -v name="$name" '!found && tolower($0) ~ "^" tolower(name) ":" { sub(/^[^:]*: */, ""); print; found = 1 }')"
  if [[ "$value" == *"$want"* ]]; then
    echo "ok    $path $name contains \"$want\""
  else
    fail "$path $name is \"$value\", expected it to contain \"$want\""
  fi
}

# Cloud Run starts the first instance on the first request, so wait for the home page before checking.
for _ in $(seq 1 30); do
  if curl -sS -o /dev/null --max-time 10 "$BASE/"; then break; fi
  sleep 2
done

expect_status / 200
expect_status /mixes 200
expect_status "/mixes?tags=house" 200
expect_status /music 302
expect_status /geo 302
expect_status /work 200
expect_status /discogs-alert 200
expect_status /pods 200
expect_status /pods/privacy 200
expect_status /cv 200
expect_status /robots.txt 200
expect_status /sitemap.xml 200
expect_status /thesis 200
expect_status /favicon.ico 200
expect_status /static/favicon.svg 200
expect_status /static/apple-touch-icon.png 200
expect_status /static/styles/compiled.css 200
expect_status /static/styles/home.css 200
expect_status /static/images/download.svg 200
expect_status /static/images/bunnypod-icon.svg 200
expect_status /static/images/paper-grain.png 200
expect_status /static/images/paper-flecks.png 200
expect_status /static/fonts/Raleway-Bold.ttf 200
expect_status /lost 404
expect_status /no-such-page 404

expect_header / Content-Security-Policy "default-src 'none'"
expect_header / Content-Security-Policy "frame-ancestors 'none'"
expect_header /mixes Content-Security-Policy "frame-src https://w.soundcloud.com"
expect_header / Strict-Transport-Security "max-age=63072000"
expect_header / X-Content-Type-Options "nosniff"
expect_header / X-Frame-Options "DENY"
expect_header / Referrer-Policy "strict-origin-when-cross-origin"
expect_header / Permissions-Policy "camera=()"
expect_header / Cross-Origin-Opener-Policy "same-origin"
expect_header /cv Content-Type "application/pdf"
expect_header /static/favicon.svg Content-Type "image/svg+xml"
expect_header /lost Content-Security-Policy "default-src 'none'"

# expect_redirect <other-address> <path>
expect_redirect() {
  local other="${1%/}" path="$2" got
  got="$(curl -sS -o /dev/null --max-time 30 -w '%{http_code} %{redirect_url}' "$other$path" || true)"
  if [[ "$got" == "301 $BASE$path" ]]; then
    echo "ok    $other$path redirects to $BASE$path"
  else
    fail "$other$path -> \"$got\", expected \"301 $BASE$path\""
  fi
}

for other in "$@"; do
  expect_redirect "$other" "/mixes?tags=house"
done

if [[ "$failures" -gt 0 ]]; then
  echo "$failures check(s) failed against $BASE"
  exit 1
fi
echo "All checks passed against $BASE"
