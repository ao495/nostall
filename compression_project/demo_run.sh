#!/bin/bash
# Simple demonstration script for the compression CLI

set -euo pipefail

# Run extreme and hybrid modes on the mini data set.  Suppress JSON output
python3 compression_cli.py --mode extreme --input bench/mini_50.txt > /dev/null
python3 compression_cli.py --mode hybrid  --input bench/mini_50.txt > /dev/null

# Determine today's date for summary file names
today=$(date +%Y-%m-%d)
ext_summary="logs/extreme_${today}.summary.csv"
hyb_summary="logs/hybrid_${today}.summary.csv"

# Generate a simple bench_summary.txt by reading the per‑run summary CSVs
output="bench/bench_summary.txt"
python3 - "$ext_summary" "$hyb_summary" "$output" <<'PY'
import sys, csv, os

ext_file, hyb_file, out_file = sys.argv[1], sys.argv[2], sys.argv[3]
rows = []
for mode, f in [("extreme", ext_file), ("hybrid", hyb_file)]:
    if not os.path.exists(f):
        rows.append((mode, "N/A", "N/A", "N/A", "N/A", "N/A", "N/A"))
        continue
    with open(f, encoding="utf-8") as fp:
        reader = csv.reader(fp)
        header = next(reader, None)
        last = None
        for row in reader:
            last = row
    if last:
        total, succ, fail, ret, avg_rate, throughput = last
        rows.append((mode, total, succ, fail, ret, avg_rate, throughput))
    else:
        rows.append((mode, "N/A", "N/A", "N/A", "N/A", "N/A", "N/A"))

with open(out_file, "w", encoding="utf-8") as fo:
    fo.write("Mode,Total,Success Rate,Failure Rate,Return Rate,Avg Compression,Throughput\n")
    for r in rows:
        fo.write(",".join(r) + "\n")
PY

echo "Bench summary generated at $output"