import csv
from pathlib import Path

project_dir = Path(__file__).resolve().parent.parent
logs_dir = project_dir / 'logs'
bench_dir = project_dir / 'bench'
bench_dir.mkdir(parents=True, exist_ok=True)

fields = ['mode', 'total', 'success_rate', 'failure_rate', 'return_rate', 'avg_compression', 'throughput_rps']
modes = ['standard', 'auto', 'extreme', 'hybrid']
rows = []
for mode in modes:
    summary_path = logs_dir / f"{mode}_2025-10-04.summary.csv"
    if not summary_path.exists():
        continue
    with summary_path.open('r', encoding='utf-8') as handle:
        reader = csv.reader(handle)
        next(reader, None)  # header
        data = next(reader, None)
    if not data:
        continue
    rows.append({
        'mode': mode,
        'total': data[0],
        'success_rate': data[1],
        'failure_rate': data[2],
        'return_rate': data[3],
        'avg_compression': data[4],
        'throughput_rps': data[5],
    })

csv_path = bench_dir / 'balanced_summary.csv'
with csv_path.open('w', newline='', encoding='utf-8') as handle:
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

text_path = bench_dir / 'balanced_summary.txt'
with text_path.open('w', encoding='utf-8') as handle:
    handle.write('Balanced dataset benchmark summary\n')
    for row in rows:
        handle.write(
            f"- {row['mode']}: total {row['total']}, success {row['success_rate']}, "
            f"failure {row['failure_rate']}, return {row['return_rate']}, "
            f"avg_compression {row['avg_compression']}, throughput {row['throughput_rps']} records/sec\n"
        )
