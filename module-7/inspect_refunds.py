"""The Step 4 check as an Inspect AI task over the recorded refund runs."""

import sys

from inspect_ai import Epochs, Task, eval, task
from inspect_ai.dataset import Sample
from inspect_ai.scorer import CORRECT, INCORRECT, Score, accuracy, scorer
from inspect_ai.solver import solver

from check import passed
from recordings import MODELS, REFUNDS, load_passes, read_json, reply_of


@solver
def recorded(model):
    """Stands in for a live agent: takes the turns from the recording."""
    passes = load_passes(model)

    async def solve(state, generate):
        turns = passes[state.epoch - 1][state.sample_id]
        state.store.set("turns", turns)
        state.output.completion = reply_of(turns)
        return state

    return solve


@scorer(metrics=[accuracy()])
def right_refunds():
    """Your check from Step 1."""
    async def score(state, target):
        ok = passed(state.store.get("turns"), state.metadata["right"])
        return Score(value=CORRECT if ok else INCORRECT)

    return score


@task
def refunds(model="sonnet"):
    right = read_json(REFUNDS / "right_answers.json")
    samples = [Sample(id=rid, input=turns[0]["text"], metadata={"right": right[rid]})
               for rid, turns in load_passes(model)[0].items()]
    return Task(dataset=samples, solver=recorded(model), scorer=right_refunds(),
                epochs=Epochs(3, ["mean", "at_least_3"]))


if __name__ == "__main__":
    for model in sys.argv[1:] or MODELS:
        log = eval(refunds(model), model="mockllm/model", display="none", log_dir="logs")[0]
        cells = [f"{score.reducer} {score.metrics['accuracy'].value:.3f}" for score in log.results.scores]
        print(f"{model:8}{log.status:9}{'   '.join(cells)}")
