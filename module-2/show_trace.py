# show_trace.py - send one recorded question through your instrumented app code
# and print the trace it produces. The exporter keeps the spans in memory, so
# this needs no Langfuse server and adds nothing to one that is running.
import json
from textwrap import shorten

from langfuse import Langfuse
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import supportmate, tracing
from evalkit.store import FixtureStore
from evalkit.traffic import user_for

# Same client as get_langfuse() builds, with your mask, but exporting to memory.
exporter = InMemorySpanExporter()
tracing._client = Langfuse(
    public_key="pk-lf-show-trace", secret_key="sk-lf-show-trace",
    host="http://127.0.0.1:1",       # never contacted: the exporter is replaced
    span_exporter=exporter, mask=tracing.mask,
)

# c016 is one of the recorded conversations in which the customer types PII.
question = FixtureStore("data/fixtures").get(
    model="claude-sonnet", prompt_version="v1", app_version="v1",
    conversation_id="c016", turn=1, run_index=0)["user"]
print(f"customer typed:\n  {question}\n")

supportmate.answer(question, conversation_id="c016", user_id=user_for("c016"))
tracing._client.flush()


def show(span, indent=""):
    attrs = span.attributes
    seconds = (span.end_time - span.start_time) / 1e9
    print(f"{indent}{span.name}  [{attrs['langfuse.observation.type']}, {seconds:.1f} s]")
    for key in sorted(attrs):
        # the type is printed above; Langfuse adds a release only on CI machines
        if (key.startswith("langfuse.internal")
                or key in ("langfuse.observation.type", "langfuse.release")):
            continue
        name = key.removeprefix("langfuse.")
        if key == "langfuse.observation.input" and attrs[key].startswith("["):
            print(f"{indent}  {name}:")
            for message in json.loads(attrs[key]):
                print(f"{indent}    {message['role']}: {shorten(message['content'], 170)}")
        else:
            print(f"{indent}  {name}: {shorten(str(attrs[key]), 170)}")
    for child in spans:
        if child.parent and child.parent.span_id == span.context.span_id:
            show(child, indent + "    ")


spans = exporter.get_finished_spans()
print(f"trace as exported ({len(spans)} spans):\n")
for span in spans:
    if span.parent is None:
        show(span)
