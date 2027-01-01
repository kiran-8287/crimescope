#!/usr/bin/env bash
set -euo pipefail

rm -rf dist
mkdir -p dist/analysis
cp -R frontend/. dist/
cp -R analysis/output dist/analysis/output
