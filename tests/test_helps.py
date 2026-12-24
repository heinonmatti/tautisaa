"""The advice file of the page: short labels, icons the page has, and a link for every disease.

What the links say has to be read by a person. These tests only guard the form.
"""

import json
import pathlib
import re
import unittest

from site_samples import SEASONAL, TILES

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
HELPS = json.loads((SITE / "data" / "helps.json").read_text(encoding="utf-8"))
ICONS = (SITE / "js" / "icons.js").read_text(encoding="utf-8")
ABOUT = (SITE / "tietoa.html").read_text(encoding="utf-8")
HOSTS = {"www.ecdc.europa.eu", "www.cdc.gov", "www.ttl.fi", "thl.fi", "blogi.thl.fi", "www.terveyskirjasto.fi", "www.hus.fi"}


class Advice(unittest.TestCase):
    def test_every_disease_has_one_to_five_short_labels(self):
        self.assertEqual(set(HELPS), set(TILES + SEASONAL))
        for name, advice in HELPS.items():
            self.assertTrue(1 <= len(advice["items"]) <= 5, name)
            for item in advice["items"]:
                for language in ("fi", "en"):
                    with self.subTest(name, label=item[language]):
                        self.assertTrue(1 <= len(item[language].split()) <= 3)
                        self.assertLessEqual(len(item[language]), 24)

    def test_the_page_has_every_icon(self):
        for name, advice in HELPS.items():
            for item in advice["items"]:
                with self.subTest(name, icon=item["icon"]):
                    self.assertRegex(ICONS, r"(?m)^\s+%s: '<" % re.escape(item["icon"]))

    def test_flu_and_covid_advise_the_ill_and_the_one_who_wants_to_stay_well(self):
        """A mask on the ill protects others, a tight respirator protects its wearer: the page says both."""
        for name in ("flu", "covid"):
            icons = [item["icon"] for item in HELPS[name]["items"]]
            with self.subTest(name):
                self.assertIn("mask", icons)
                self.assertIn("respirator", icons)
                self.assertIn("FFP2", next(item["fi"] for item in HELPS[name]["items"] if item["icon"] == "respirator"))

    def test_the_about_page_follows_the_research_report_on_masks(self):
        """DESIGN.md names the report. It says that a mask protects its wearer too, and a respirator clearly better."""
        self.assertEqual(ABOUT.count("https://urn.fi/URN:ISBN:978-952-287-974-5"), 2, "once in each language")
        for denied in ("eivät ole ratkaisseet", "ei ole maskia terveille", "have not settled", "does not include masks"):
            with self.subTest(denied):
                self.assertNotIn(denied, ABOUT)

    def test_every_disease_links_to_a_public_body_in_both_languages(self):
        for name, advice in HELPS.items():
            for language in ("fi", "en"):
                links = advice["sources"][language]
                self.assertTrue(1 <= len(links) <= 2, name)
                for link in links:
                    with self.subTest(name, url=link["url"]):
                        self.assertIn(re.match(r"https://([^/]+)/", link["url"]).group(1), HOSTS)
                        self.assertTrue(link["name"])


if __name__ == "__main__":
    unittest.main()
