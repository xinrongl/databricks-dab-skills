#!/usr/bin/env bash
# Usage: safe-deploy.sh <bundle-root> <target>
# Thin wrapper around 'databricks bundle deploy' that prevents flag injection.
set -euo pipefail

BUNDLE_ROOT="${1:?bundle root required}"
TARGET="${2:?target required}"

cd "$BUNDLE_ROOT"
exec databricks bundle deploy --target "$TARGET"
