"""Compare three LLMs on the same 16 refund requests, three passes each."""

import random

from check import passed
from recordings import MODELS, REFUNDS, load_passes, read_json

RIGHT = read_json(REFUNDS / "right_answers.json")


def score(model):
    """{request id: [True or False for each of the three passes]}"""
    passes = load_passes(model)
    return {rid: [passed(requests[rid], RIGHT[rid]) for requests in passes] for rid in RIGHT}


def all_passes(results):
    """pass^k: how many requests the agent got right on every pass."""
    # TODO: results maps each request id to a list of three booleans.
    #   Count the requests whose list is all True.
    raise NotImplementedError("Module 7: implement all_passes - see the lab")


def bootstrap_gap(a, b, resamples=10_000, seed=7):
    """95% interval for (pass rate of a) - (pass rate of b), in points."""
    rng = random.Random(seed)
    # TODO: 1. For each request, take passes of a minus passes of b.
    #   2. Draw 16 of those gaps with replacement (rng.choices) and add them
    #      up. Do that `resamples` times and sort the sums.
    #   3. The interval runs from the 2.5% position to the 97.5% position.
    #      Divide by the 48 runs per model and multiply by 100 for points.
    raise NotImplementedError("Module 7: implement bootstrap_gap - see the lab")


if __name__ == "__main__":
    scores = {model: score(model) for model in MODELS}
    print(f"{'':14}{'pass 1':>8}{'pass 2':>8}{'pass 3':>8}{'all runs':>17}{'right all 3 times':>20}")
    for model, results in scores.items():
        per_pass = [sum(passes[i] for passes in results.values()) for i in range(3)]
        total = f"{sum(per_pass)}/48 ({sum(per_pass) / 48:.1%})"
        cells = "".join(f"{f'{n}/16':>8}" for n in per_pass)
        print(f"{model:14}{cells}{total:>17}{f'{all_passes(results)}/16':>20}")
    idle = sum(passed([], actions) for actions in RIGHT.values())
    print(f"an agent that never does anything would score {idle}/16")
    print()
    for a, b in [("sonnet", "haiku"), ("sonnet", "gemini"), ("haiku", "gemini")]:
        gap = 100 * (sum(map(sum, scores[a].values())) - sum(map(sum, scores[b].values()))) / 48
        low, high = bootstrap_gap(scores[a], scores[b])
        verdict = "too close to call" if low <= 0 <= high else f"{a} is ahead"
        print(f"{a} - {b}: {gap:+.1f} points, 95% interval {low:+.1f} to {high:+.1f}: {verdict}")
