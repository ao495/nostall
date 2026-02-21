from .mini_types import XPPacket


class XPEngine:
    def __init__(self) -> None:
        self.reuse_counter: dict[str, int] = {}

    def calc_xp(
        self,
        problem_id: str,
        mini_id: str,
        success: float,
        problem_type: str,
    ) -> XPPacket:
        reuse = self.reuse_counter.get(mini_id, 0)
        generalize = 1 if problem_type != "general" else 0

        xp = 0.6 * success + 0.3 * reuse + 0.1 * generalize

        self.reuse_counter[mini_id] = reuse + 1

        return XPPacket(
            problem_id=problem_id,
            mini_id=mini_id,
            success=success,
            reuse=reuse,
            generalize=generalize,
            xp_delta=round(xp, 3),
        )
