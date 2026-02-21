import json
from datetime import datetime
from pathlib import Path
from statistics import mean

TELE_DIR = Path("media/driver_os")
LATEST = TELE_DIR / "latest_boot_report.json"
HIST = TELE_DIR / "driver_os_history.ndjson"


def mtime(p: Path):
    if not p.exists():
        return None
    return datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")


def read_latest():
    d = json.loads(LATEST.read_text(encoding="utf-8"))
    comps = d.get("stability_components") or {}
    return {
        "stability_final": d.get("stability_final"),
        "stability": d.get("stability"),
        "scoring_applied": d.get("scoring_applied"),
        "sigma_norm": comps.get("sigma_norm"),
        "sigma_weight": comps.get("sigma_weight"),
        "telemetry_dir": str(TELE_DIR.resolve()),
    }


def read_hist_lines():
    if not HIST.exists():
        return []
    lines = [ln for ln in HIST.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines]


def main():
    print("=== PATHS ===")
    print("telemetry_dir:", TELE_DIR.resolve())
    print("latest_boot_report:", LATEST.resolve(), "mtime:", mtime(LATEST))
    print("ndjson:", HIST.resolve(), "mtime:", mtime(HIST))

    if not LATEST.exists() or not HIST.exists():
        print("missing files. check paths above.")
        return

    print("\n=== latest_boot_report.json ===")
    latest = read_latest()
    for key, value in latest.items():
        print(f"{key}: {value}")

    rows = read_hist_lines()
    print("\n=== ndjson tail ===")
    if not rows:
        print("no history rows")
        return
    print("runs_total:", len(rows))
    tail1 = rows[-1]
    print("tail1.stability:", tail1.get("stability"))
    print("tail1.scoring_applied:", tail1.get("scoring_applied"))
    print("tail1.patch_id:", tail1.get("patch_id"))
    print("tail1.timestamp:", tail1.get("timestamp"))

    tail5 = rows[-5:]
    st5 = [r.get("stability") for r in tail5]
    print("\nlast5.stability:", st5)
    st5_num = [x for x in st5 if isinstance(x, (int, float))]
    print("mean(last5.stability):", round(mean(st5_num), 3) if st5_num else None)


if __name__ == "__main__":
    main()
