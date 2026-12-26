"""Fills a scratch vault for the panel check: one appointment, two loose ends and a goal without a project."""
import json
import pathlib
import shutil
import sys

vault = pathlib.Path(sys.argv[1])
shutil.copytree(pathlib.Path(__file__).resolve().parents[2] / "integrations/tasknotes/fixtures/vault", vault)
for note in [*(vault / "Tasks").glob("*.md"), *(vault / "Daily").glob("*.md")]:
    note.unlink()
settings = vault / ".obsidian/plugins/tasknotes/data.json"
settings.write_text(json.dumps({**json.loads(settings.read_text()), "fieldMapping": {
    "scheduled": "planned", "timeEstimate": "estimate", "dateModified": "modified"}}))
(vault / "Perseverance").mkdir()
(vault / "Perseverance/Goals.md").write_text("# Goals\n## Speak French at work\n")
for title, extra in (("Go to the Chinese church", "planned: '2026-12-15T10:30'\nestimate: 90\n"),
                     ("Describe your weekend aloud", "projects: [French]\n"), ("Sort the photos", "")):
    modified = "2026-12-02" if "weekend" in title else "2026-12-01"
    (vault / f"Tasks/{title}.md").write_text(
        f"---\nmdbase_type: task\nid: {title}\ntitle: {title}\nstatus: open\n{extra}"
        f"dateCreated: '2026-12-01T09:00:00Z'\nmodified: '{modified}T10:00:00Z'\n---\n")
