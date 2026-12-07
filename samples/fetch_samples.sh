#!/bin/sh
# Re-download the sample ETDs listed in SOURCES.md from the Zambia National ETD Portal.
cd "$(dirname "$0")" || exit 1
for id in 7245 8478 8802 9016 9165 9180 9276 9382; do
  curl -sSL --max-time 150 -o "unza-$id.pdf" "https://netd.ac.zm/theses/unza-$id/pdf" && echo "unza-$id.pdf"
done
