import json
from pathlib import Path
from statistics import mean

LATEST = Path("media/driver_os/latest_boot_report.json")

HIST = Path("media/driver_os/driver_os_history.ndjson")


def _fmt(value):
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "T" if value else "F"
    try:
        return f"{float(value):.3f}"
    except Exception:
        return str(value)


def print_last_five_breakdown(rows):
    if not rows:
        return
    print("\n=== last-five breakdown (components) ===")
    header = ["ts", "base", "lat_pen", "sigma_n", "sigma_w", "wu_scale", "wu_bonus"]
    print(" | ".join(header))
    print("-" * (len(" | ".join(header)) + 2))
    for row in rows[-5:]:
        ts = (row.get("timestamp") or "")[-8:]
        cols = [
            ts,
            _fmt(row.get("c_base")),
            _fmt(row.get("c_latency_penalty")),
            _fmt(row.get("c_sigma_norm")),
            _fmt(row.get("c_sigma_weight")),
            _fmt(row.get("c_warmup_scale")),
            _fmt(row.get("c_warmup_bonus")),
        ]
        print(" | ".join(cols))


def read_rows():
    if not HIST.exists():
        print(f"[DriverOS] missing: {HIST}")
        return []
    rows = []
    for line in HIST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def seq(rows, key):
    return [row.get(key) for row in rows]


def tail(arr, n):
    if len(arr) <= n:
        return arr
    return arr[-n:]


def main():
    rows = read_rows()
    if not rows:
        return

    st = seq(rows, "stability")
    la = seq(rows, "latency_score")
    sg = seq(rows, "sync_sigma")
    rb = seq(rows, "rollback_used")

    print("=== Driver OS Dashboard ===")
    print(f"runs_total: {len(rows)}")
    print("last five trends:")
    print("stability:", tail(st, 5))
    print("latency:  ", tail(la, 5))
    print("sigma:    ", tail(sg, 5))
    print("rollback: ", tail(rb, 5))
    print_last_five_breakdown(rows)

    if len(st) >= 5:
        print(f"stability_mean_5: {mean(tail([v for v in st if isinstance(v, (int, float))], 5)):.3f}")

    if LATEST.exists():
        latest = json.loads(LATEST.read_text(encoding="utf-8"))
        comps = latest.get("stability_components") or {}
        if comps:
            print("\n=== stability_components ===")
            print("stability_final:", latest.get("stability_final"))
            for key in ("base", "latency_penalty", "warmup_scale", "warmup_bonus", "sigma_norm", "sigma_weight"):
                if key in comps:
                    print(f"{key}: {comps[key]}")


if __name__ == "__main__":
    main()
