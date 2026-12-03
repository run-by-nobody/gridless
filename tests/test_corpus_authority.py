"""Every corpus case says who vouches for its expected result (corpus/AUTHORITY.md).  Standard library only."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_corpus  # noqa: E402


class AuthorityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, problems = run_corpus.load_cases()
        assert not problems, problems

    def test_no_case_is_unsorted(self):
        left = [c["id"] for c in self.cases if run_corpus.authority(c) == "documentation, unsorted"]
        self.assertEqual(left, [])

    def test_example_carries_the_page_text(self):
        # "example" means copied from a page: the copy must be in the case, with where it comes from.
        bad = [c["id"] for c in self.cases
               if c.get("authority") == "example" and not (c.get("quote") and c.get("page"))]
        self.assertEqual(bad, [])

    def test_claim_is_only_example(self):
        bad = [c["id"] for c in self.cases if "claim" in c and c["claim"] != "example"]
        self.assertEqual(bad, [])

    def test_team_from_documentation_says_why(self):
        # A case that cites documentation but was ruled team names the rule of ours it needs.
        bad = [c["id"] for c in self.cases
               if c.get("authority") == "team" and "documentation" in c["source"].lower() and not c.get("why_team")]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
