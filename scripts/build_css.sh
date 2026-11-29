#!/usr/bin/env bash
# Compile the SCSS in app/static/scss/ to app/static/styles/compiled.css.
#
# Uses the Dart Sass version locked in package-lock.json, the same version the Dockerfile uses. Needs Node.
# To recompile on every change while editing styles, run: npm run watch:css
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -d node_modules/sass ]]; then
  # --ignore-scripts: no package runs code at install time.
  # --omit=optional: skips the native file watcher, which only "watch:css" can use.
  npm ci --ignore-scripts --omit=optional --no-audit --no-fund
fi
npm run --silent build:css
echo "Built app/static/styles/compiled.css"
