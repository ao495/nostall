BASE_XP = {
    "SUCCESS": 100,
    "FAIL_TEST": 40,
    "FAIL_LINT": 30,
    "FAIL_BUILD": 10,
    "FAIL_DIFF": 30,
    "TIMEOUT": 5,
}


def distribute_xp(status, score, contributions):
    base = BASE_XP.get(status, 0)
    xp = {}
    for mini, ratio in contributions.items():
        xp[mini] = int(base * score * ratio)
    return xp
