"""Entry point for booting the NoStall Driver OS via Cursor manifest."""

from __future__ import annotations

import argparse
from pathlib import Path

from driver_pipeline import describe_report, run_driver_pipeline
from templates.driver_pipeline_integration_template import cursor_manifest_builder


def main() -> int:
    parser = argparse.ArgumentParser(description="Boot the Cursor Driver via the DriverPipeline ABI.")
    parser.add_argument("--skip-tests", action="store_true", help="Skip sanity testing during the cycle.")
    parser.add_argument("--telemetry", default="media/driver_os", help="Directory used for telemetry output.")
    args = parser.parse_args()

    report = run_driver_pipeline(
        cursor_manifest_builder,
        skip_tests=args.skip_tests,
        telemetry_dir=Path(args.telemetry),
    )
    print(describe_report(report))
    append_ndjson(
        report_path=Path(args.telemetry) / "latest_boot_report.json",
        ndjson_path=Path(args.telemetry) / "driver_os_history.ndjson",
    )
    return 0


def _fmt(value: object) -> str:
    try:
        return f"{float(value):.3f}"
    except Exception:
        return str(value) if value is not None else "-"


def emit_one_line_summary(row: dict, summary_path: Path) -> None:
    ts = row.get("timestamp", "")
    st = row.get("stability")
    lat = row.get("latency_score")
    err = row.get("error_rate")
    sig = row.get("sync_sigma")
    rb = row.get("rollback_used")
    dev = row.get("device_type", "driver")
    pid = row.get("patch_id")
    line = (
        f"[DriverOS] ts={ts} dev={dev} st={_fmt(st)} lat={_fmt(lat)} err={_fmt(err)} "
        f"sigma={_fmt(sig)} rb={rb} patch={pid} "
        f"(base={_fmt(row.get('c_base'))} lat_pen={_fmt(row.get('c_latency_penalty'))} "
        f"sn={_fmt(row.get('c_sigma_norm'))} sw={_fmt(row.get('c_sigma_weight'))} "
        f"wu={_fmt(row.get('c_warmup_bonus'))})"
    )
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with summary_path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)


def append_ndjson(report_path: Path, ndjson_path: Path) -> None:
    import json
    from datetime import datetime

    data = json.loads(report_path.read_text(encoding="utf-8"))
    comps = data.get("stability_components") or {}
    row = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "stability": data.get("stability_final", data.get("metrics", {}).get("stability", data.get("stability"))),
        "latency_score": data.get("metrics", {}).get("latency_score", data.get("latency_score")),
        "error_rate": data.get("metrics", {}).get("error_rate", data.get("error_rate")),
        "sync_sigma": data.get("metrics", {}).get("sync_sigma", data.get("sync_sigma")),
        "patch_id": data.get("patch_id") or data.get("patch", {}).get("patch_id"),
        "patch_count": data.get("patch_count") or data.get("patch", {}).get("count"),
        "rollback_used": data.get("rollback_triggered", data.get("rollback_used")),
        "rollback_reason": data.get("rollback_reason"),
        "stability_final": data.get("stability_final"),
        "scoring_applied": data.get("scoring_applied", False),
        "c_base": comps.get("base"),
        "c_latency_penalty": comps.get("latency_penalty"),
        "c_sigma_norm": comps.get("sigma_norm"),
        "c_sigma_weight": comps.get("sigma_weight"),
        "c_warmup_scale": comps.get("warmup_scale"),
        "c_warmup_bonus": comps.get("warmup_bonus"),
        "device_type": data.get("device_type") or data.get("metrics", {}).get("device_type") or "driver",
    }
    ndjson_path.parent.mkdir(parents=True, exist_ok=True)
    with ndjson_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    emit_one_line_summary(row, ndjson_path.parent / "driver_os_summary.log")


if __name__ == "__main__":
    raise SystemExit(main())

