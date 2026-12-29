"""Fills a scratch vault for the attic: a year of made-up thoughts, and a Desk with papers. ARGV: the vault."""
import datetime
import json
import os
import pathlib
import sys

vault = pathlib.Path(sys.argv[1])
root = vault / "Perseverance/Catch"
for name in ("Perseverance/Catch/thoughts", "Perseverance/Catch/answers", "Perseverance/Catch/titles", "Desk", "Library/Mind", "Library/Concepts", "Library/Reading and words"):
    (vault / name).mkdir(parents=True)
YES = ("Better not: « je suis plein » can also mean drunk.", "Say « j’ai bien mangé » or « je n’ai plus faim ».")
ROWS = [  # text, days ago, hour, private, answer, title of the page
    ("Why does bread go stale faster in the fridge?", 1, 21, False, None, ""),
    ("Can I say « je suis plein » after a meal?", 3, 13, False, YES, ""),
    ("How does a heat pump warm a house with cold air?", 40, 8, False, ("Cold air still holds heat.", "The fluid is colder than the air outside."), ""),
    ("What was the name of the film with the lighthouse and the two keepers?", 95, 23, False, None, ""),
    ("Is there a word for the light between the leaves?", 130, 17, False, None, ""),
    ("Почему кошки мурлычут?", 210, 20, False, None, ""),
    ("Do bees sleep?", 280, 11, False, None, ""),
    ("https://example.invalid/tools?ref=a#part", 290, 15, False, None, "Tools that work without a connection"),
    ("https://www.example.org/letters", 12, 22, False, None, "How to write a letter nobody expects"),
    ("https://example.com/a/very/long/address/that/has/no/title", 60, 9, False, None, ""),
    ("Anytype", 75, 14, False, ("An app for notes that keeps them on your own devices.", ""), ""),
    ("Zettelkasten", 200, 10, False, None, ""),
    ("komorebi", 131, 17, False, None, ""),
    ("Obsidian Canvas", 20, 19, False, None, ""),
    ("The dentist said to come back in spring", 33, 16, False, None, ""),
    ("Lend the drill to the neighbour on the second floor", 5, 18, False, None, ""),
    ("A shelf above the desk would keep the table free for drawing", 160, 12, False, None, ""),
    ("bicycle lock code is in the blue notebook", 85, 9, True, None, ""),
    ("what I would really like to ask her", 18, 23, True, None, ""),
]
now = datetime.datetime.now().astimezone()
for n, (text, days, hour, private, answer, title) in enumerate(ROWS):
    id = f"000000{n:02}-0000-4000-8000-000000000000"
    at = (now - datetime.timedelta(days=days)).replace(hour=hour, minute=n)
    (root / f"thoughts/{id}.json").write_text(json.dumps(
        {"schema_version": "catch_thought.v1", "id": id, "device": "phone" if n % 3 else "laptop", "created_at": at.isoformat(timespec="seconds"), "private": private, "text": text}))
    if answer:
        (root / f"answers/{id}.json").write_text(json.dumps({"schema_version": "catch_answer.v1", "id": id, "lead": answer[0], "why": answer[1], "plan": None}))
    if title:
        (root / f"titles/{id}.json").write_text(json.dumps({"schema_version": "catch_title.v1", "id": id, "title": title}))
for name, days in (("Silas Marner", 400), ("Services", 90)):
    (vault / f"Desk/{name}.md").write_text(f"{name}\n")
    os.utime(vault / f"Desk/{name}.md", (now.timestamp() - days * 86400,) * 2)
