import json
import subprocess
from pathlib import Path

TARGETS = Path("devices/http_targets.json")


def run_one(target: dict[str, object]) -> None:
    cmd = [
        "py",
        "driver_os_bootstrap.py",
        "--device",
        "http",
        "--target-url",
        str(target["url"]),
        "--skip-tests",
    ]
    print(f"\n=== target={target['name']} url={target['url']} ===")
    subprocess.run(cmd, check=False)


def main():
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))
    for target in targets:
        run_one(target)


if __name__ == "__main__":
    main()
