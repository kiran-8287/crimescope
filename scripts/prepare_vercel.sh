#!/usr/bin/env bash
set -euo pipefail

rm -rf dist
mkdir -p dist/analysis
cp -R frontend dist/frontend
cp -R analysis/output dist/analysis/output

cat > dist/index.html <<'EOF'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="refresh" content="0; url=./frontend/index.html">
    <title>CrimeScope</title>
  </head>
  <body>
    <p>Opening <a href="./frontend/index.html">CrimeScope</a>...</p>
  </body>
</html>
EOF
