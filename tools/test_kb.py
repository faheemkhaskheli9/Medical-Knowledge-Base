"""Tests for the knowledge base tool: lookup, safety notices, MCP protocol and checks."""
import datetime
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import kb

BASE = kb.KnowledgeBase()


class FrontMatterTests(unittest.TestCase):
    def test_lists_and_values(self):
        meta, body = kb.parse_front_matter("---\ntitle: A\nsources:\n  - One: x\n  - Two\nregion: UK\n---\n\n# A\n")
        self.assertEqual(meta, {"title": "A", "sources": ["One: x", "Two"], "region": "UK"})
        self.assertEqual(body, "# A\n")

    def test_page_without_front_matter(self):
        self.assertEqual(kb.parse_front_matter("# A\n"), ({}, "# A\n"))


class SearchTests(unittest.TestCase):
    def first(self, query):
        return BASE.search(query)[0]["path"].split("/")[-1]

    def test_expected_page_is_first(self):
        for query, page in {
            "tylenol maximum dose": "paracetamol.md", "chest pain": "red-flags.md",
            "metformin eGFR 25": "metformin.md", "snake bite": "first-aid.md",
            "UTI in pregnancy": "urinary-tract-infection.md", "suicidal": "crisis-support.md",
            "afib anticoagulation": "atrial-fibrillation.md", "mini-stroke": "stroke-tia.md",
            "CKD albuminuria": "chronic-kidney-disease.md", "NEWS2": "clinical-scores.md",
            "flu antivirals": "influenza.md", "covid treatment": "covid-19.md",
            "iron deficiency anemia": "iron-deficiency-anaemia.md", "PCOS": "polycystic-ovary-syndrome.md",
            "Addison disease": "adrenal-insufficiency.md", "HRT": "menopause.md",
            "thyrotoxicosis": "hyperthyroidism.md", "renal colic": "kidney-stones.md",
            "alcohol withdrawal": "alcohol-use-disorder.md", "sciatica": "low-back-pain.md",
            "preeclampsia": "pre-eclampsia.md", "AKI creatinine": "acute-kidney-injury.md",
            "barking cough": "bronchiolitis-croup.md", "diarrhea": "acute-gastroenteritis.md",
        }.items():
            with self.subTest(query=query):
                self.assertEqual(self.first(query), page)

    def test_terms_match_whole_words(self):
        self.assertIsNone(kb.term_pattern("tia").search("initial"))
        self.assertTrue(kb.term_pattern("statin").search("statins"))

    def test_unknown_term_returns_nothing(self):
        self.assertEqual(BASE.search("zzzunknownzzz"), [])

    def test_query_without_terms(self):
        with self.assertRaises(kb.KBError):
            BASE.search("what is the")

    def test_generic_words_do_not_outrank_the_drug(self):
        self.assertEqual(self.first("epipen dose child"), "epinephrine.md")
        self.assertEqual(self.first("tb treatment"), "tuberculosis.md")


class GetTests(unittest.TestCase):
    def test_lookup_forms(self):
        for name in ("metformin", "Metformin", "docs/medicines/monographs/metformin.md",
                     "medicines/monographs/metformin"):
            with self.subTest(name=name):
                self.assertTrue(BASE.get(name)["path"].endswith("/metformin.md"))
        self.assertTrue(BASE.get("tylenol")["path"].endswith("/paracetamol.md"))

    def test_section(self):
        content = BASE.get("asthma", "red flags")["content"]
        self.assertTrue(content.startswith("## Red flags"))
        with self.assertRaisesRegex(kb.KBError, "Sections:"):
            BASE.get("asthma", "nonexistent")

    def test_files_outside_the_index_are_unreachable(self):
        for name in ("../AGENTS.md", "/etc/passwd", "docs/../README.md", "docs/medicines/_template.md", ""):
            with self.subTest(name=name), self.assertRaises(kb.KBError):
                BASE.get(name)

    def test_missing_page_warns_absence_is_not_safety(self):
        with self.assertRaisesRegex(kb.KBError, "not evidence of safety"):
            BASE.get("unobtainium")


class NoticeTests(unittest.TestCase):
    def page(self, reviewer, date="2026-12-01"):
        return {"reviewed_by": reviewer, "last_reviewed": date}

    def test_review_status_is_always_stated(self):
        today = datetime.date(2026, 12, 24)
        self.assertIn("NOT clinician-reviewed", BASE.notice(self.page(kb.PENDING), today))
        self.assertIn("NOT clinician-reviewed", BASE.notice(self.page(""), today))
        self.assertIn("not clinical guidance", BASE.notice(self.page(kb.NOT_CLINICAL), today))
        self.assertIn("Reviewed by A. Person, MD", BASE.notice(self.page("A. Person, MD"), today))

    def test_staleness(self):
        today = datetime.date(2026, 12, 24)
        self.assertNotIn("STALE", BASE.notice(self.page(kb.PENDING), today))
        self.assertIn("STALE", BASE.notice(self.page(kb.PENDING, "2025-01-01"), today))
        self.assertIn("STALE", BASE.notice(self.page(kb.PENDING, "unknown"), today))


class McpTests(unittest.TestCase):
    def call(self, method, params=None, mid=1):
        return kb.handle(BASE, {"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})

    def tool(self, name, /, **arguments):
        return self.call("tools/call", {"name": name, "arguments": arguments})["result"]

    def test_initialize_negotiates_version(self):
        for asked, given in (("2024-11-05", "2024-11-05"), ("1999-01-01", kb.PROTOCOLS[0])):
            self.assertEqual(self.call("initialize", {"protocolVersion": asked})["result"]["protocolVersion"], given)

    def test_notifications_get_no_reply(self):
        self.assertIsNone(kb.handle(BASE, {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_tools(self):
        self.assertEqual({t["name"] for t in self.call("tools/list")["result"]["tools"]},
                         {"search_kb", "get_page", "list_pages"})
        self.assertIn("NOT clinician-reviewed", self.tool("search_kb", query="warfarin")["content"][0]["text"])
        page = self.tool("get_page", name="warfarin")["content"][0]["text"]
        self.assertIn("Status:", page)
        self.assertIn("Sources:", page)
        self.assertIn("asthma.md", self.tool("list_pages", folder="conditions")["content"][0]["text"])

    def test_bad_arguments_are_tool_errors(self):
        for name, args in (("search_kb", {}), ("search_kb", {"query": 5}), ("search_kb", {"query": "a", "x": 1}),
                           ("search_kb", {"query": "warfarin", "limit": "5"}), ("get_page", {"name": " "}),
                           ("list_pages", {"folder": "nope"})):
            with self.subTest(name=name, args=args):
                self.assertTrue(self.tool(name, **args)["isError"])

    def test_protocol_errors(self):
        self.assertEqual(self.call("nope")["error"]["code"], -32601)
        self.assertEqual(self.call("tools/call", {"name": "nope"})["error"]["code"], -32602)
        self.assertEqual(kb.handle(BASE, [])["error"]["code"], -32600)

    def test_stdio_process(self):
        lines = [json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                 json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}), "not json",
                 json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                             "params": {"name": "get_page", "arguments": {"name": "ibuprofen"}}})]
        done = subprocess.run([sys.executable, kb.__file__, "mcp"], input="\n".join(lines) + "\n",
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        replies = [json.loads(line) for line in done.stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, None, 2])
        self.assertEqual(replies[1]["error"]["code"], -32700)
        self.assertEqual(done.stderr, "")


class CheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        shutil.copytree(kb.ROOT, self.root, ignore=shutil.ignore_patterns(".git", "site", "__pycache__"))

    def errors(self):
        return "\n".join(kb.check(self.root)[0])

    def test_repository_is_consistent(self):
        self.assertEqual(self.errors(), "")

    def test_unindexed_page_is_reported(self):
        (self.root / "docs/conditions/new.md").write_text("# New\n", encoding="utf-8")
        found = self.errors()
        for text in ("needs 'reviewed_by'", "missing from KB-INDEX.md", "missing from mkdocs.yml nav",
                     "condition pages", "out of date"):
            self.assertIn(text, found)

    def test_broken_root_link_is_reported(self):
        with (self.root / "AGENTS.md").open("a", encoding="utf-8") as handle:
            handle.write("\n[x](docs/none.md)\n")
        self.assertIn("broken link docs/none.md", self.errors())

    def test_old_page_is_a_warning_not_an_error(self):
        errors, warnings = kb.check(self.root, today=datetime.date(2030, 1, 1))
        self.assertEqual(errors, [])
        self.assertTrue(warnings)


if __name__ == "__main__":
    unittest.main()
