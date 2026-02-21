def eval_build(build):
    return build.ok


def eval_test(test):
    return test.passed / test.total if test.total else 0.0


def eval_lint(lint):
    if lint.errors > 0:
        return 0.0
    return max(0.0, 1.0 - 0.05 * lint.warnings)


def eval_diff(diff):
    if diff.changed_lines > diff.allowed_lines:
        return 0.0
    return 1.0
