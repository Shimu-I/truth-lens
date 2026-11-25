#!/usr/bin/env bash
# Rebuilds app/web/vendor/pipeline3d.js (Three.js + the scene in app/web/src/pipeline3d.js).
# Only needed if you change the 3D scene. The built file is committed, so running the app needs no Node.
set -euo pipefail
cd "$(dirname "$0")/../app/web"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
(cd "$WORK" && npm init -y >/dev/null && npm install three@0.187.0 esbuild@0.28.2 >/dev/null 2>&1)
"$WORK/node_modules/.bin/esbuild" src/pipeline3d.js --bundle --minify --format=iife --global-name=Pipeline3D \
  --alias:three="$WORK/node_modules/three" --alias:three/examples="$WORK/node_modules/three/examples" \
  --resolve-extensions=.js --outfile=vendor/pipeline3d.js
ls -la vendor/pipeline3d.js
