# test_genesis_ema.py
from genesis_ema import update_seed_ema


def main() -> None:
    seed_good = {"id": "good", "ema_score": 0.5, "ema_n": 0}
    seed_bad = {"id": "bad", "ema_score": 0.5, "ema_n": 0}
    for _ in range(5):
        update_seed_ema(seed_good, {"health": 95}, alpha=0.2)
        update_seed_ema(seed_bad, {"health": 45}, alpha=0.2)

    print("good:", seed_good)
    print("bad:", seed_bad)

    seed_fast = {"id": "fast", "ema_score": 0.5, "ema_n": 0}
    update_seed_ema(seed_fast, {"health": 60, "mode": "FAST", "neg_floor": 0.10}, alpha=0.2)
    print("fast reward/floor:", seed_fast["last_reward"], seed_fast["ema_score"])


if __name__ == "__main__":
    main()
