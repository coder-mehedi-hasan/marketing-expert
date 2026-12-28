#!/usr/bin/env bash
# Run every script test in the repository. No network and no API key needed.
#
#     ./run_tests.sh
#
# Needs Python 3.8 or later. Exits with 1 if any suite fails.
set -u
cd "$(dirname "$0")"

failed=0
total=0

while IFS= read -r dir; do
  total=$((total + 1))
  if output=$(cd "$dir" && python3 -m unittest discover -p 'test_*.py' 2>&1); then
    summary=$(printf '%s\n' "$output" | grep -E '^Ran [0-9]+ tests?' | tail -1)
    echo "PASS  $dir  ($summary)"
  else
    failed=$((failed + 1))
    echo "FAIL  $dir"
    printf '%s\n' "$output" | tail -30
  fi
done < <(find . -type f -name 'test_*.py' -not -path '*/__pycache__/*' -exec dirname {} \; | sort -u)

# Shared modules are copied into each tool so every folder installs on its own.
# The copies of each one must stay identical.
#   ytapi.py      the YouTube Data API client
#   sitecrawl.py  the site crawler
#   gscexport.py  the reader for Search Console and analytics exports
#   pagespeed.py  the client for the PageSpeed Insights API
for shared in ytapi.py sitecrawl.py test_sitecrawl.py gscexport.py test_gscexport.py pagespeed.py test_pagespeed.py; do
  first=""
  while IFS= read -r copy; do
    if [ -z "$first" ]; then
      first="$copy"
    elif ! cmp -s "$first" "$copy"; then
      failed=$((failed + 1))
      echo "FAIL  $copy differs from $first. Copy one over the other."
    fi
  done < <(find . -type f -name "$shared" | sort)
done

echo
if [ "$failed" -eq 0 ]; then
  echo "All $total test suites passed."
else
  echo "$failed check(s) failed."
  exit 1
fi
