from pathlib import Path

path = Path('bench/generate_bench_summary.py')
text = path.read_text(encoding='utf-8')
old = "- AI??: needs {row['needs_ai']}, fixed {row['ai_fixed']}, failed {row['ai_failed']}, ??? {row['ai_success_rate']*100:.2f}%\\n\\n"
if old not in text:
    raise SystemExit('Text block not found')
new = "- AI??: needs {row['needs_ai']}, fixed {row['ai_fixed']}, failed {row['ai_failed']}, ??? {row['ai_success_rate']:.2f}%\\n\\n"
path.write_text(text.replace(old, new), encoding='utf-8')
