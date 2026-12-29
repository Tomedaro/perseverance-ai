"""Fills a scratch vault for the panel check: one waiting thought, two answers, one private thought, one plan, and one link."""
import datetime
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "Perseverance/Catch"
for name in ("thoughts", "answers", "marks"):
    (root / name).mkdir(parents=True)
ROWS = [
    ("Why does bread go stale faster in the fridge?", None, False),
    ("Can I say « je suis plein » after a meal?",
     ("Say « j’ai bien mangé » or « je n’ai plus faim ».",
      "« Je suis plein » is understood, but it can also mean drunk, and for an animal it means pregnant.\n\n"
      "Try it: « Merci, c’était très bon, mais je n’ai plus faim. »"), False),
    ("How does a heat pump warm a house with cold air?",
     ("Cold air still holds heat.", "The fluid in the pump is colder than the air outside, so heat flows into it."), False),
    ("Вещи на продажу", None, True),
    ("Go to the Chinese church tomorrow", ("Sit near the back the first time.", "You can watch before you join in."), False),
    ("https://example.invalid/tools?ref=a#part", None, False),
]
now = datetime.datetime.now().astimezone()
for n, (text, answer, private) in enumerate(ROWS):
    id = f"0000000{n}-0000-4000-8000-000000000000"
    at = (now - datetime.timedelta(seconds=60 * n)).isoformat(timespec="seconds")
    (root / f"thoughts/{id}.json").write_text(json.dumps(
        {"schema_version": "catch_thought.v1", "id": id, "device": "phone", "created_at": at, "private": private, "text": text}))
    if answer:
        plan = {"sure": True, "title": "Go to the Chinese church", "time": "",
                "day": (now.date() + datetime.timedelta(days=1)).isoformat()} if "tomorrow" in text else None
        (root / f"answers/{id}.json").write_text(json.dumps(
            {"schema_version": "catch_answer.v1", "id": id, "lead": answer[0], "why": answer[1], "plan": plan}))
