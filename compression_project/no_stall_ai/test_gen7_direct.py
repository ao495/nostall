#!/usr/bin/env python
"""Direct test of _execute_gen7_law_evolution"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from nostall_parallel_runner import _execute_gen7_law_evolution

# Create a minimal learning_state
learning_state = {
    "observation_cycle_count": 19,
    "flow_delta_history": [0.1, 0.2, 0.15],
    "flow_snapshot": {},
    "structure_snapshot": {}
}

print(f"[Before] observation_cycle_count: {learning_state['observation_cycle_count']}")

# Call Gen-7
_execute_gen7_law_evolution(learning_state)

print(f"[After] observation_cycle_count: {learning_state['observation_cycle_count']}")

if learning_state.get("observation_cycle_count") % 10 == 0:
    print("✅ Gen-7 would fire!")
    if "gen7_evolution_log" in learning_state and learning_state["gen7_evolution_log"]:
        print(f"Gen-7 log entries: {len(learning_state['gen7_evolution_log'])}")
else:
    print(f"❌ Gen-7 would NOT fire (next at {20 - (learning_state['observation_cycle_count'] % 10)})")
