"""Copy-ready DriverPipeline hook integration template for stitching Cursor or any manifest into NoStall."""

from __future__ import annotations

from templates.driver_mini_template import DriverMiniTemplate

from driver_pipeline import describe_report, run_driver_pipeline


def cursor_manifest_builder() -> DriverMiniTemplate:
    template = DriverMiniTemplate(
        target_type="device",
        target_name="Cursor",
        endpoint="cursor://local",
        capabilities=["read", "write", "event", "command"],
        notes="Cursor driver manifest used by the pipeline hook template.",
    )
    template.add_input_schema("cursor_command", "string", True, "Natural-language instruction for Cursor.")
    template.add_input_schema("context", "json", False, "Ambient context from Loop.")
    template.add_output_schema("ack", "string", "Acknowledgement for Cursor.")
    template.add_output_schema("trace", "json", "Structured activity trace for scoring.")
    template.add_trigger(
        "event",
        condition="cursor_command != ''",
        action="invoke_mini",
        note="Ensure Cursor instructions reach Mini before dispatch.",
    )
    return template


def execute_cursor_driver_sequence(*, skip_tests: bool = False) -> None:
    report = run_driver_pipeline(cursor_manifest_builder, skip_tests=skip_tests)
    print(describe_report(report))


if __name__ == "__main__":
    execute_cursor_driver_sequence()
