#!/usr/bin/env python3
"""
Usage: python3 enumerate-bundle-files.py <bundle-root>

Two-pass bundle file discovery:
  Pass 1: read databricks.yml, extract include: patterns
  Pass 2: expand each pattern (glob) relative to bundle root

Prints all config file paths, one per line, sorted.
Always includes databricks.yml itself.
"""
import glob
import os
import re
import sys


def parse_include_patterns(path: str) -> list:
    """Extract include: list entries from databricks.yml without a YAML library."""
    patterns = []
    in_include = False
    with open(path) as f:
        for line in f:
            stripped = line.rstrip()
            # Top-level 'include:' key (no leading whitespace)
            if re.match(r'^include\s*:', stripped):
                in_include = True
                continue
            if in_include:
                m = re.match(r'^\s+-\s+(.+)', stripped)
                if m:
                    patterns.append(m.group(1).strip().strip("\"'"))
                elif stripped and not stripped[0].isspace():
                    # Another top-level key — include block is over
                    in_include = False
    return patterns


def main():
    if len(sys.argv) < 2:
        print("Usage: enumerate-bundle-files.py <bundle-root>", file=sys.stderr)
        sys.exit(1)

    bundle_root = sys.argv[1]
    databricks_yml = os.path.join(bundle_root, "databricks.yml")

    if not os.path.isfile(databricks_yml):
        print(f"NOT_FOUND: {databricks_yml}", file=sys.stderr)
        sys.exit(1)

    files = {os.path.abspath(databricks_yml)}

    # Pass 1: read include patterns from databricks.yml
    patterns = parse_include_patterns(databricks_yml)

    # Pass 2: expand each pattern relative to bundle root
    for pattern in patterns:
        abs_pattern = os.path.join(bundle_root, pattern)
        matched = glob.glob(abs_pattern, recursive=True)
        for f in matched:
            files.add(os.path.abspath(f))

    for f in sorted(files):
        print(f)


if __name__ == "__main__":
    main()
