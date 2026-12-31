#!/usr/bin/env python3
"""The attic: what lies in which corner, what a decision writes and how it is taken back, and the titles of caught pages."""
from __future__ import annotations

import http.server
import json
import os
import threading
import time
import unittest
from datetime import date, timedelta
from unittest import mock

import catch_smoke
from ai_system import attic, catch, titles
from ai_system.files import Refused, Told
from catch_smoke import Model, planned


class Attic(unittest.TestCase):
    phone, answer, cli = catch_smoke.Catch.phone, catch_smoke.Catch.answer, catch_smoke.Catch.cli

    def setUp(self):
        catch_smoke.Catch.setUp(self)
        self.attic = attic.Attic(self.store, self.state, catch.add_plans)
        for folder in ("Desk/Unsorted", "Library/Mind", "Library/Concepts", ".obsidian"):
            (self.vault / folder).mkdir(parents=True)

    def paper(self, name, text="text\n", days=1):
        path = self.vault / name
        path.write_text(text)
        os.utime(path, (time.time() - days * 86400,) * 2)
        return path

    def notes(self):
        return {str(p.relative_to(self.vault)): p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}

    def corners(self, **asked):
        return {r["text"] or r["kind"]: r for r in self.attic.view(**asked)["rows"]}

    def test_each_thing_has_one_corner_and_private_ones_say_nothing(self):
        for text in ("Why is the sky blue? ", "\u4e3a\u4ec0\u4e48\uff1f", "https://www.example.org/a?b", "Anytype", "Ask the dentist about Friday", "https://a.example is this good?", "Cool, I'll need one (https://b.example/x)."):
            self.phone(text)
        self.phone("my secret word", private=True)
        found = {text.strip(): r["kind"] for text, r in self.corners().items()}
        self.assertEqual(found, {"Why is the sky blue?": "question", "\u4e3a\u4ec0\u4e48\uff1f": "question", "https://www.example.org/a?b": "link", "Anytype": "word",
                                 "Ask the dentist about Friday": "remark", "https://a.example is this good?": "question", "Cool, I'll need one (https://b.example/x).": "link", "private": "private"})
        self.assertEqual(self.corners()["https://www.example.org/a?b"]["site"], "example.org")
        self.assertEqual([(r["address"], r["words"]) for t, r in self.corners().items() if "b.example" in t], [("https://b.example/x", "Cool, I'll need one")])
        self.assertNotIn("secret", json.dumps(self.attic.view()))
        self.assertIn("my secret word", self.corners(box=True))
        code, seen = self.cli("attic", text="{}")
        self.assertEqual((code, len(seen["rows"]), "secret" in json.dumps(seen)), (0, 8, False))

    def test_the_round_takes_what_has_an_answer_then_what_waited_longest(self):
        old, new = self.phone("Old?", minutes=9000), self.phone("New?", minutes=5)
        word, secret = self.phone("Anytype"), self.phone("hush", private=True)
        self.assertEqual(self.attic.view()["round"], [old, word, secret])
        self.store.mark(old, "x")  # no known mark
        (self.store.root / "answers").mkdir()
        (self.store.root / f"answers/{new}.json").write_text(json.dumps({"id": new, "lead": "Yes.", "why": ""}))
        self.assertEqual(self.attic.view()["round"][0], new)
        self.attic.decide({"what": "leave", "id": new})
        self.assertEqual(self.attic.view()["round"][0], old)     # it rests, and lies where it lay
        self.assertFalse(self.corners()["New?"]["settled"])
        with mock.patch.object(attic, "REST_DAYS", 0):
            self.assertEqual(self.attic.view()["round"][0], new)
        self.attic.undo()
        self.assertEqual(self.attic.view()["round"][0], new)

    def test_every_decision_can_be_taken_back(self):
        question = self.phone("Can I say \u00ab je suis plein \u00bb?")
        self.answer(Model())
        secret = self.phone("hush", private=True)
        self.paper("Desk/A paper.md")
        before = self.notes()
        for asked in ({"what": "settle", "id": question}, {"what": "keep", "id": question}, {"what": "plan", "id": question},
                      {"what": "leave", "id": question}, {"what": "settle", "id": secret},
                      {"what": "paper-shelf", "id": "Desk/A paper.md", "shelf": "Mind"}, {"what": "paper-go", "id": "Desk/A paper.md"},
                      {"what": "paper-stays", "id": "Desk/A paper.md"}):
            with self.subTest(asked):
                self.assertTrue(self.attic.decide(asked))
                self.assertTrue(self.attic.view()["undo"])
                if asked["what"] not in ("leave", "paper-stays"):
                    self.assertNotEqual(self.notes(), before)
                self.attic.undo()
                self.assertEqual(self.notes(), before)
                with self.assertRaisesRegex(Told, "nothing to take back"):
                    self.attic.undo()

    def test_what_is_settled_leaves_the_lists_and_can_still_be_found(self):
        plan = self.phone("Go to the Chinese church tomorrow")
        self.answer(Model(planned()))
        self.attic.decide({"what": "settle", "id": plan})
        self.assertEqual((catch.view(self.store, self.state)["rows"], self.attic.view()["round"]), ([], []))
        self.assertEqual([r["id"] for r in catch.find(self.store, self.state, "church")["rows"]], [plan])
        self.assertTrue(self.store.marks()["read"] and self.store.marks()["thought"])  # which the phone goes by

    def test_a_note_holds_his_words_and_the_answer_and_replaces_nothing(self):
        asked, link = self.phone("Can I say: \u00ab je suis plein \u00bb?"), self.phone("https://www.example.org/a")
        self.answer(Model({"lead": "Better not.", "why": "It can mean drunk.\n\nTry another."}))
        mine = self.paper("Desk/example.org.md", "mine")
        self.assertIn("Can I say", self.attic.decide({"what": "keep", "id": asked}))
        note = next(p for p in (self.vault / "Desk").glob("Can I say*"))
        self.assertEqual(note.read_text().split("\nCaught on ")[0], "Can I say: \u00ab je suis plein \u00bb?\n\n> Better not.\n>\n> It can mean drunk.\n>\n> Try another.\n")
        self.attic.decide({"what": "keep", "id": link})
        self.assertIn("https://www.example.org/a", (self.vault / "Desk/example.org 2.md").read_text())
        self.assertEqual(mine.read_text(), "mine")
        (self.vault / "Desk/example.org 2.md").write_text("he wrote on")
        with self.assertRaisesRegex(Told, "changed that note"):
            self.attic.undo()
        self.assertEqual((self.vault / "Desk/example.org 2.md").read_text(), "he wrote on")

    def test_planning_from_a_corner(self):
        plan = self.phone("Go to the Chinese church tomorrow")
        self.answer(Model(planned(time="10:30")))
        remark, again = self.phone("Ask the dentist / about Friday"), self.phone("Ask the dentist / about Friday")
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.assertIn(tomorrow, self.attic.decide({"what": "plan", "id": plan}))
        tasks = lambda: {p.stem: p.read_text() for p in (self.vault / "TaskNotes/Tasks").glob("*.md")}
        self.assertIn(f"{tomorrow}T10:30", tasks()["Go to the Chinese church"])
        for id in (remark, again):
            self.assertIn("loose ends", self.attic.decide({"what": "plan", "id": id}))
        self.assertEqual(len(tasks()), 3)  # the same name twice: the second one gets its date
        self.attic.undo()
        self.assertEqual(len(tasks()), 2)
        with self.assertRaisesRegex(Told, "stays in its box"):
            self.attic.decide({"what": "plan", "id": self.phone("hush", private=True)})

    def test_a_private_thought_never_becomes_a_note_or_a_task(self):
        secret = self.phone("hush", private=True)
        before = self.notes()
        for what in ("keep", "plan"):
            self.assertEqual(self.cli("decide", text=json.dumps({"what": what, "id": secret})), (1, {"ok": False, "error": "A private thought stays in its box."}))
        self.assertEqual(self.notes(), before)

    def test_a_paper_moves_only_when_no_link_breaks(self):
        self.paper("Desk/Free.md", "[[Tied]] [a page](https://a.example/b) [[#here]]")
        self.paper("Desk/Tied.md")
        self.paper("Library/Mind/By place.md", "see [[Desk/Tied|this]]")
        self.paper("Desk/Near.md", "[x](../Library/Mind/a.md)")
        self.paper("Desk/Coded name.md")
        self.paper("Library/Mind/Coded.md", "[x](Desk/Coded%20name.md)")
        self.paper("Desk/Twin.md"), self.paper("Desk/Unsorted/Twin.md"), self.paper("Library/Mind/To twin.md", "[[Twin]]")
        self.paper("Library/Mind/Taken.md"), self.paper("Desk/Taken.md")
        before = self.notes()
        for name in ("Tied", "Near", "Coded name", "Twin", "Taken"):
            with self.subTest(name), self.assertRaises(Told):
                self.attic.decide({"what": "paper-shelf", "id": f"Desk/{name}.md", "shelf": "Mind"})
        for asked in ({"id": "Desk/Free.md", "shelf": "../.."}, {"id": "Desk/../Library/Mind/Taken.md", "shelf": "Mind"}, {"id": "Desk/Free.md"}):
            with self.assertRaises(Told):
                self.attic.decide({"what": "paper-shelf", **asked})
        self.assertEqual(self.notes(), before)
        self.attic.decide({"what": "paper-shelf", "id": "Desk/Free.md", "shelf": "Mind"})
        self.assertTrue((self.vault / "Library/Mind/Free.md").is_file())

    def test_a_paper_shows_how_it_begins(self):
        (self.vault / "Files").mkdir()
        (self.vault / "Files/A picture.png").write_bytes(b"x")
        (self.vault.parent / "outside.png").write_bytes(b"x")
        self.paper("Desk/Cards.md", "---\ntags: [flashcards]\n---\n# Cards\n## Capitals\n\nKenya::Nairobi\n<!--SR:!2022-03-12,3,250-->\n- [ ] **ask** [[People/Ann|Ann]] about [this](https://a.example)\n---\n", days=1757)
        self.paper("Desk/Chart.md", "![[a picture.png|300]]\n", days=3)
        self.paper("Desk/Far.md", "![x](../../outside.png)\n", days=2)
        self.paper("Desk/Blank.md", "", days=0)
        self.paper("Desk/Long.md", "word \n" * 30_000, days=1)
        found = {p["title"]: p for p in self.attic.view()["papers"]}
        self.assertEqual((found["Cards"]["lines"], found["Cards"]["words"]), (["Capitals", "Kenya::Nairobi", "ask Ann about this"], 6))
        self.assertRegex(found["Cards"]["since"], r"\A[A-Z][a-z]+ 20\d\d\Z")
        self.assertEqual((found["Chart"]["lines"], found["Chart"]["picture"], found["Chart"]["since"]), ([], str(self.vault / "Files/A picture.png"), "3 days ago"))
        self.assertEqual((found["Far"]["picture"], found["Blank"]["lines"], found["Blank"]["since"], found["Long"]["since"]), ("", [], "today", "yesterday"))
        self.assertEqual((len(found["Long"]["lines"]), found["Long"]["whole"], found["Cards"]["whole"]), (attic.LOOK_LINES, False, True))
        self.assertEqual(attic.begins("---\nno end of it", "x")[0], ["no end of it"])

    def test_a_round_that_waited_knows_what_he_moved_himself(self):
        for n in range(7):
            self.paper(f"Desk/{n}.md", days=n + 1)
        going = [p["path"] for p in self.attic.view()["papers"]]
        os.rename(self.vault / going[1], self.vault / "Library/Mind/5.md")
        (self.vault / going[2]).write_text("he worked on it\n")
        found = self.attic.view(papers=going)["papers"]
        self.assertEqual({p["path"] for p in found}, {going[0], going[2], going[3], going[4]})
        self.assertEqual(next(p["since"] for p in found if p["path"] == going[2]), "today")
        self.assertEqual(self.attic.view(papers=[])["papers"], [])

    def test_a_paper_that_was_open_is_moved_only_after_obsidian_saved_it(self):
        path = self.paper("Desk/Open.md", "one\n")

        def saved(seconds):
            self.assertGreater(seconds, 2)  # as late as Obsidian writes
            path.write_text("one and his last words\n")
        with mock.patch.object(attic.time, "sleep", saved):
            self.attic.decide({"what": "paper-shelf", "id": "Desk/Open.md", "shelf": "Mind", "opened": True})
        self.assertIn("last words", (self.vault / "Library/Mind/Open.md").read_text())
        self.paper("Desk/Shut.md")
        with mock.patch.object(attic.time, "sleep", lambda _: self.fail("it was never open")):
            self.attic.decide({"what": "paper-go", "id": "Desk/Shut.md"})

    def test_the_desk_comes_once_a_week_with_the_oldest_papers(self):
        for n in range(8):
            self.paper(f"Desk/{n}.md", days=n + 1)
        self.assertEqual([p["title"] for p in self.attic.view()["papers"]], ["7", "6", "5", "4", "3"])
        self.attic.decide({"what": "paper-stays", "id": "Desk/7.md"})
        self.assertEqual(self.attic.view()["papers"][0]["title"], "6")
        self.attic.decide({"what": "paper-go", "id": "Desk/6.md"})
        self.attic.decide({"what": "desk-done"})
        self.assertEqual(self.attic.view()["papers"], [])
        self.assertEqual(self.attic.undo(), "Taken back: \u201c6\u201d.")  # the last one of the round too
        self.assertTrue((self.vault / "Desk/6.md").is_file())
        with mock.patch.object(attic, "DESK_DAYS", 0):
            self.assertTrue(self.attic.view()["papers"])
        self.assertEqual(self.attic.view()["shelves"], ["Concepts", "Mind"])


class Titles(unittest.TestCase):
    phone, answer, cli = catch_smoke.Catch.phone, catch_smoke.Catch.answer, catch_smoke.Catch.cli
    setUp = catch_smoke.Catch.setUp

    def ask(self, fetch):
        catch.answer_waiting(self.store, self.state, Model(), fetch)

    def test_each_caught_link_is_asked_once_and_a_private_one_never(self):
        link, _, _ = self.phone("https://a.example/x y".replace(" y", "")), self.phone("https://b.example", private=True), self.phone("https://c.example what is it?")
        asked = []
        for _ in range(2):
            self.ask(lambda url: asked.append(url) or "A page")
        self.assertEqual((sorted(asked), self.store.title(link)), (["https://a.example/x", "https://c.example"], "A page"))
        self.store.mark(link, "deleted")
        self.store.purge()
        self.assertEqual(self.store.title(link), "")

    def test_an_unreachable_page_is_tried_a_few_times_and_one_without_a_title_once(self):
        self.phone("https://a.example")
        for code, times in (("page_unreachable", catch.MAX_FAILURES), ("page_not_public", 1)):
            asked = []

            def fetch(url, code=code, asked=asked):
                asked.append(url)
                raise Refused(code)
            for _ in range(6):
                self.ask(fetch)
            self.assertEqual(len(asked), times)
            for path in (self.store.root / "titles").iterdir():
                path.unlink()

    def test_a_link_to_something_at_home_is_not_visited(self):
        hits = []

        class Page(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_response(302 if self.path == "/away" else 200)
                self.send_header("Location", "http://169.254.169.254/")
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<title>Router</title>")

            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for url in ("http://127.0.0.1/", "http://localhost/", "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://192.168.1.1/", "http://10.0.0.1", "http://2130706433/",
                    "http://169.254.169.254/", "file:///etc/passwd", "ftp://a.example", "http://user@a.example/", f"http://127.0.0.1:{server.server_port}/"):
            with self.subTest(url), self.assertRaises(Refused):
                titles.fetch(url)
        self.assertEqual(hits, [])
        with mock.patch.object(titles.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("93.184.216.34", 80)), (0, 0, 0, "", ("10.0.0.1", 80))]), \
                self.assertRaisesRegex(Refused, "page_not_public"):
            titles.fetch("http://two-faced.example/")
        # The same server, as if it stood on the open internet: its title, and no step from there to an address at home.
        connect, local = titles.socket.create_connection, ("127.0.0.1", server.server_port)
        real = titles._open_address
        with mock.patch.object(titles, "_open_address", lambda host, port: "192.0.2.1" if host == "a.example" else real(host, port)), \
                mock.patch.object(titles.socket, "create_connection", lambda at, timeout: connect(local, timeout)):
            self.assertEqual(titles.fetch("http://a.example/page"), "Router")
            with self.assertRaisesRegex(Refused, "page_not_public"):
                titles.fetch("http://a.example/away")
        self.assertEqual(hits, ["/page", "/away"])

    def test_what_a_page_calls_itself(self):
        for body, kind, title in ((b"<html><TITLE lang=fr>\n Caf\xe9 &amp; th\xe9 </TITLE>", "text/html; charset=iso-8859-1", "Caf\u00e9 & th\u00e9"),
                                  ('<meta charset="windows-1251"><title>\u0412\u0435\u0449\u0438</title>'.encode("cp1251"), "text/html", "\u0412\u0435\u0449\u0438"),
                                  ("<title>a\u202eb\u200bc\x07</title>".encode(), "text/html", "abc"), (b"<title>x</title>", "text/html; charset=nonsense", "x"),
                                  (b"<p>no title", "text/html", "")):
            self.assertEqual(titles.read_title(body, kind), title)


if __name__ == "__main__":
    unittest.main()
