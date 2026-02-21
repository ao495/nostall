import shutil
import unittest
from pathlib import Path

from nostall_os.mini_limit_detector import MiniLimitDetector


class TestMiniLimitDetector(unittest.TestCase):
    def setUp(self) -> None:
        self.state_dir = Path("tests/tmp_state")
        shutil.rmtree(self.state_dir, ignore_errors=True)
        self.detector = MiniLimitDetector(state_root=self.state_dir)

    def tearDown(self) -> None:
        shutil.rmtree(self.state_dir, ignore_errors=True)

    def test_trigger_thresholds(self) -> None:
        event = {
            "coordination_cost": 0.6,
            "drift_rate": 0.18,
            "sigma_chaos": 0.22,
            "success_delta": -0.25,
            "signal_count": 4,
            "signals": ["coordination_overload", "drift_explosion", "sigma_instability", "performance_collapse"],
        }
        self.detector.record_limit_event(event)
        self.assertTrue(self.detector.should_limit())

    def test_non_trigger(self) -> None:
        event = {
            "coordination_cost": 0.1,
            "drift_rate": 0.01,
            "sigma_chaos": 0.02,
            "success_delta": 0.05,
            "signal_count": 0,
            "signals": [],
        }
        self.detector.record_limit_event(event)
        self.assertFalse(self.detector.should_limit())


if __name__ == "__main__":
    unittest.main()
