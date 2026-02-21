# test_genesis_bias.py
import json

from genesis_routing_bias import apply_genesis_bias


def main() -> None:
    base_mini = {
        "ExplorerMini": 1.0,
        "NavigatorMini": 1.0,
        "DiffScanMini": 1.0,
        "CriticMini": 1.0,
    }
    base_model = {
        "high_creativity": 1.0,
        "medium_high_creativity": 1.0,
        "balanced": 1.0,
        "stability_bias": 1.0,
    }
    base_gate = 0.65

    genesis_items = [{
        "id": "genesis_dummy_1",
        "predicted_gain": 0.82,
        "confidence": 0.78,
        "mini_suggestions": ["ExplorerMini", "NavigatorMini"],
        "model_bias": "high_creativity",
        "origin": {"field_peak": {"x": 0.8, "y": 0.6, "strength": 0.9}},
        "path": [{"t": 0, "x": 0.82, "y": 0.61}, {"t": 4, "x": 0.70, "y": 0.68}],
    }]

    for mode in ["SAFE", "RESEARCH", "FAST"]:
        mini2, model2, gate2, rat = apply_genesis_bias(
            base_mini, base_model, base_gate, genesis_items, operation_mode=mode
        )
        print("\n===", mode, "===")
        print("gate:", base_gate, "->", gate2)
        print("mini:", mini2)
        print("model:", model2)
        print("rationale:", json.dumps(rat, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
