from dataclasses import dataclass
from typing import Dict, Iterable, List

from evaluation.evaluation_types import (
    BuildResult,
    DiffResult,
    EvaluationInput,
    EvaluationOutput,
    LintResult,
    TestResult,
)
from evaluation.evaluate_merge import evaluate
from dictionary_mini import dictionary_mini, DictionaryOutput
from minis.diff_safety_mini import run_diff_safety


@dataclass
class MiniOutput:
    name: str
    artifacts: Dict[str, object]
    contribution: float
    trace: Dict[str, object]


def normalize_contributions(outputs: Iterable[MiniOutput]) -> Dict[str, float]:
    outputs_list = list(outputs)
    total = sum(o.contribution for o in outputs_list)
    if total <= 0:
        per = 1 / max(len(outputs_list), 1)
        return {o.name: per for o in outputs_list}
    return {o.name: o.contribution / total for o in outputs_list}


def coding_mini(spec: str, hints: list[str] | None = None) -> MiniOutput:
    code = f"# code for {spec}\n"
    if hints:
        code += "\n".join(f"# hint: {hint}" for hint in hints) + "\n"
    code += "print('hello world')"
    return MiniOutput(
        name="CodingMini",
        artifacts={"code": code},
        contribution=0.45,
        trace={"lines": len(code.splitlines())},
    )


def test_mini(code: str) -> MiniOutput:
    result = TestResult(passed=1, total=1)
    return MiniOutput(
        name="TestMini",
        artifacts={"test": result},
        contribution=0.2,
        trace={"passed": result.passed},
    )


def lint_mini(code: str) -> MiniOutput:
    lint = LintResult(errors=0, warnings=0)
    return MiniOutput(
        name="LintMini",
        artifacts={"lint": lint},
        contribution=0.15,
        trace={"errors": lint.errors, "warnings": lint.warnings},
    )


def diff_mini(code: str) -> MiniOutput:
    diff = DiffResult(changed_lines=10, allowed_lines=20)
    return MiniOutput(
        name="DiffMini",
        artifacts={"diff": diff},
        contribution=0.15,
        trace={"changed": diff.changed_lines},
    )


def fix_mini(code: str, failures: str) -> MiniOutput:
    patch = f"# fix for {failures}\n{code}"
    return MiniOutput(
        name="FixMini",
        artifacts={"patch": patch},
        contribution=0.2,
        trace={"fix_for": failures},
    )


def _artifact(outputs: List[MiniOutput], name: str, key: str):
    for output in outputs:
        if output.name == name:
            return output.artifacts[key]
    raise KeyError(f"{name} missing {key}")


def assemble_evaluation_input(
    outputs: List[MiniOutput], build_ok: bool, deadline_hit: bool
) -> EvaluationInput:
    contributions = normalize_contributions(outputs)
    build_result = BuildResult(ok=build_ok, exit_code=0 if build_ok else 1)
    test_result: TestResult = _artifact(outputs, "TestMini", "test")
    lint_result: LintResult = _artifact(outputs, "LintMini", "lint")
    diff_result: DiffResult = _artifact(outputs, "DiffMini", "diff")

    return EvaluationInput(
        build=build_result,
        test=test_result,
        lint=lint_result,
        diff=diff_result,
        contributions=contributions,
        deadline_hit=deadline_hit,
    )


def run_code_pipeline(spec: str, deadline_hit: bool = False) -> EvaluationOutput:
    dict_output = dictionary_mini(spec, {})
    dict_mini = MiniOutput(
        name="DictionaryMini",
        artifacts={"hints": dict_output.hints},
        contribution=0.05,
        trace={"source": dict_output.source},
    )

    code_output = coding_mini(spec, hints=dict_output.hints)
    test_output = test_mini(code_output.artifacts["code"])
    lint_output = lint_mini(code_output.artifacts["code"])
    diff_output = diff_mini(code_output.artifacts["code"])
    safety = run_diff_safety(
        original=code_output.artifacts["code"],
        patched=code_output.artifacts["code"],
    )
    safety_mini = MiniOutput(
        name="DiffSafetyMini",
        artifacts={"safety": safety},
        contribution=0.01,
        trace={"score": safety["safety_score"]},
    )

    outputs = [dict_mini, code_output, test_output, lint_output, diff_output, safety_mini]
    eval_input = assemble_evaluation_input(outputs, build_ok=True, deadline_hit=deadline_hit)
    verdict = evaluate(eval_input)
    verdict.trace["safety"] = safety

    if verdict.action == "fix":
        fix_output = fix_mini(code_output.artifacts["code"], verdict.status)
        outputs.append(fix_output)
        eval_input = assemble_evaluation_input(outputs, build_ok=True, deadline_hit=deadline_hit)
        verdict = evaluate(eval_input)
        verdict.trace["safety"] = safety

    return verdict
