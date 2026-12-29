"""LLM-as-judge plumbing for evalkit.

A judge turns one (judge_id, iteration, example_id) into a structured verdict:

    {"verdict": "pass" | "fail" | "unknown", "reasoning": "<one sentence>"}

- `verdict`   the judge's decision for its single criterion
- `reasoning` a one-sentence justification (write it so a human can audit it)
- `unknown`   the escape hatch: the judge may abstain when the transcript does
              not give it enough to decide. Calibration counts an `unknown` as
              a non-pass (it did not clear the bar), so an over-abstaining judge
              scores worse, not better.

Two realizations, selected by EVALKIT_MODE through `get_judge()`:

- **replay (default): `FixtureJudge`** serves recorded verdicts from a REFERENCE
  judge by explicit key - the same explicit-key idea as the completion replay
  server, applied to verdicts. A verdict pack is an ordinary fixture pack
  (evalkit.store.FixtureStore): the recorded verdict JSON is the completion
  text, keyed with model=<judge_id>, prompt_version=<iteration>,
  conversation_id=<example_id>. One replay server serves both app completions
  and judge verdicts.

  THE LOUD CAVEAT: in replay mode a judge's rubric text is inert. Editing your
  rubric changes nothing about the verdict that comes back - you are selecting
  among recorded reference-judge variants (iteration "iter1"/"iter2"/"iter3"),
  not steering a live model. Iterate your own rubric in gemini, ollama or api
  mode.

- **gemini / ollama / api: `LiveJudge`** sends your rubric plus the transcript to a real
  model over the OpenAI-compatible endpoint and parses the JSON verdict. This
  is where your rubric text actually drives behavior; results are not
  reproducible and are not byte-checked anywhere in this course.
"""

from __future__ import annotations

import json

from evalkit import modes
from evalkit.store import FixtureStore

VALID_VERDICTS = ("pass", "fail", "unknown")
ATTEMPTS = 3  # a live LLM sometimes breaks the JSON; one bad reply must not end a run


def _validate(v: dict, where: str) -> dict:
    if not isinstance(v, dict) or "verdict" not in v:
        raise ValueError(f"{where}: verdict object missing 'verdict'")
    if v["verdict"] not in VALID_VERDICTS:
        raise ValueError(f"{where}: verdict must be one of {list(VALID_VERDICTS)}, "
                         f"got {v['verdict']!r}")
    return v


class FixtureJudge:
    """Replay judge: returns the recorded reference-judge verdict, by key."""

    def __init__(self, judge_id: str, iteration: str,
                 store: FixtureStore | None = None,
                 fixtures_dir: str = "data/fixtures"):
        self.judge_id = judge_id
        self.iteration = iteration
        self.store = store or FixtureStore(fixtures_dir)

    def verdict(self, example_id: str, transcript: str = "", run_index: int = 0) -> dict:
        # the recorded verdict is found by key, so the transcript is not used
        rec = self.store.get(model=self.judge_id, prompt_version=self.iteration,
                             app_version="v1", conversation_id=example_id,
                             turn=1, run_index=run_index)
        where = f"{self.judge_id}/{self.iteration}/{example_id}"
        return _validate(json.loads(rec["completion"]), where)


class LiveJudge:
    """Real-mode judge: sends the rubric + transcript to a live model.

    Not used in replay mode and not byte-verified anywhere - real-mode output is
    qualitative only. Requires the `openai` client and a live endpoint
    (EVALKIT_MODE=gemini|ollama|api).
    """

    def __init__(self, judge_id: str, rubric: str, model: str):
        from openai import OpenAI
        base_url, api_key = modes.connection()
        self.judge_id = judge_id
        self.rubric = rubric
        self.model = model
        self._client = OpenAI(base_url=base_url, api_key=api_key)

    def verdict(self, example_id: str, transcript: str = "", run_index: int = 0) -> dict:
        if not transcript:
            raise ValueError(f"{self.judge_id}/{example_id}: a live judge needs the "
                             "transcript to grade; pass transcript=")
        prompt = (f"{self.rubric}\n\nTranscript to grade:\n{transcript}\n\n"
                  'Respond with ONLY a JSON object: '
                  '{"reasoning": "<one sentence>", "verdict": "pass"|"fail"|"unknown"}')
        where = f"{self.judge_id} (live)/{example_id}"
        for attempt in range(1, ATTEMPTS + 1):
            resp = modes.complete(
                self._client,
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
            )
            content = resp.choices[0].message.content or ""
            # small local models often put a ```json fence or a sentence around the JSON
            body = content[content.find("{"):content.rfind("}") + 1]
            try:
                return _validate(json.loads(body), where)
            except ValueError as e:  # not JSON, or JSON without a valid verdict
                if attempt == ATTEMPTS:
                    raise ValueError(f"{where}: no valid JSON verdict after {ATTEMPTS} "
                                     f"tries, last reply: {content!r}") from e


def get_judge(judge_id: str, iteration: str = "iter3", *,
              rubric: str | None = None, model: str | None = None,
              store: FixtureStore | None = None,
              fixtures_dir: str = "data/fixtures"):
    """Mode ladder: FixtureJudge in replay, LiveJudge in the live modes.

    In replay mode the `iteration` selects which recorded reference-judge
    variant answers; `rubric`/`model` are ignored (and that is the loud caveat).
    In real mode `rubric` and `model` are required and `iteration` is ignored.
    """
    if modes.mode() == modes.REPLAY:
        return FixtureJudge(judge_id, iteration, store=store, fixtures_dir=fixtures_dir)
    if rubric is None or model is None:
        raise RuntimeError("a live mode needs rubric= and model= for a LiveJudge")
    return LiveJudge(judge_id, rubric, model)
