"""One smaller step when the user says a started task is stuck (change 0024).

The prompt holds the task's name, what the user said is in the way, and the steps already offered. Nothing else: no private
line, no open applications, no notes. `day.smaller` makes the call.
"""
from __future__ import annotations

from typing import Any

from .files import Refused, one_line
from .model import COUNCIL, Question

MAX_TITLE = 300
MAX_WORDS = 500
MAX_STEP = 160
MAX_BEFORE = 5

INSTRUCTIONS = COUNCIL + """
They started a task and are stuck. Give the one next step that gets them moving:
- step: one concrete thing they can do right now, in under two minutes, with what they already have. One or two short \
sentences, at most 120 characters.

The step is a real piece of the task itself, not planning, a list, research about it or a pep talk. Leave the thinking \
to them: do not do the task, and do not give the answer or finished wording. When it is too big, name one small piece \
and where it ends. When something is missing, give the part that can be done without it. When they were already offered \
steps, give a different and smaller one.

You know only the task's name and what they say. Do not invent facts, people, files or tools. Being stuck is not a \
failure: no blame and no praise. Write in the language of what they say, else the language of the task's name. Plain \
text only. Do not use tools.
"""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["step"], "properties": {"step": {"type": "string"}}}

QUESTION = Question(INSTRUCTIONS, SCHEMA, seconds=60, nothing="No answer came back. You can ask again.",
                    instead="Try the first two minutes anyway, or stop here.")


def build_prompt(asked: dict[str, Any]) -> str:
    before = [one_line(step, MAX_STEP) for step in asked.get("before", [])][-MAX_BEFORE:]
    lines = [f"The task: {one_line(asked['title'], MAX_TITLE)}", f"They say: {one_line(asked['words'], MAX_WORDS)}"]
    if before:
        lines += ["", "## Steps already offered", *(f"- {step}" for step in before)]
    return "\n".join(lines)


def check(raw: Any) -> str:
    step = one_line(raw.get("step"), MAX_STEP + 1) if isinstance(raw, dict) else ""
    if not step or len(step) > MAX_STEP:
        raise Refused("model_invalid_output")
    return step
