#!/usr/bin/env bash
# Walk up from $PWD to find the directory containing databricks.yml.
# Prints the directory path on success, or NOT_FOUND.
dir="$PWD"
for _ in 1 2 3 4 5 6; do
  if [ -f "$dir/databricks.yml" ]; then
    echo "$dir"
    exit 0
  fi
  parent="$(dirname "$dir")"
  [ "$parent" = "$dir" ] && break
  dir="$parent"
done
echo "NOT_FOUND"
