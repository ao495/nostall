from pathlib import Path
from datetime import datetime

SNAPSHOT_DIR = Path("snapshots")
FILES = [
    Path("ace_policy_log.jsonl"),
    Path("law_application_tracker.json"),
    Path("xp_log.jsonl"),
    Path("drift_sigma_log.jsonl"),
]


def timestamp():
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")


def make_snapshot_name(path):
    return SNAPSHOT_DIR / f"{path.name}.{timestamp()}"


def copy_file(src):
    if not src.exists():
        print(f"[skip] {src} missing")
        return
    dest = make_snapshot_name(src)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(src.read_bytes())
    print(f"[saved] {dest}")


def main():
    SNAPSHOT_DIR.mkdir(exist_ok=True)
    for path in FILES:
        copy_file(path)


if __name__ == "__main__":
    main()
