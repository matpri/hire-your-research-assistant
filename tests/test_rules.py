"""Tests of the reliability rules. Run from the repository root:  python -m unittest discover tests

They work offline: sources are local text files written by the tests.
"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "plugin", "skills", "hire-your-research-assistant")
sys.path.insert(0, os.path.join(SKILL, "scripts"))

from hyra_lib import ops, outputs  # noqa: E402
from hyra_lib.store import find_excerpt, new_research, numbers_in, save, value_in_text  # noqa: E402

REPORT = ("Storage in Examplia. Annual statistical report 2025.\n\n" + "Background text without figures. " * 12 +
          "\n\nAt the end of 2024, installed battery storage in Examplia reached 1,250 MW of power and 3.4 GWh of "
          "energy capacity. Residential systems accounted for 62% of installed power.\n\n"
          "Battery storage is concentrated in the north of the country because that is where most rooftop "
          "photovoltaic systems were installed under the support scheme.\n")
OTHER = ("Examplia energy outlook.\n\n" + "General remarks on the energy system. " * 12 +
         "\n\nBy the end of 2024 the country had 1,400 MW of battery storage connected to the grid, according to "
         "the grid operator's register, which also counts systems under construction.\n")


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.path = os.path.join(d, "research.json")
        for name, text in (("report.txt", REPORT), ("outlook.txt", OTHER)):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        self.data = new_research("Battery storage in Examplia", "How much battery storage is installed?", "data")
        self.data["sub_questions"] = [{"id": "Q1", "text": "How much battery storage is installed in Examplia?"}]
        save(self.path, self.data)
        ops.add_source(self.path, self.data, file=os.path.join(d, "report.txt"),
                       meta={"tier": "primary_data", "year": 2025, "authors": ["Examplia Statistics"]})
        ops.add_source(self.path, self.data, file=os.path.join(d, "outlook.txt"),
                       meta={"tier": "official_report", "year": 2025, "authors": ["Energy Agency"]})

    def tearDown(self):
        self.tmp.cleanup()

    def row(self, **kw):
        base = {"sq": "Q1", "kind": "value", "item": "Installed battery power", "value": 1250, "unit": "MW",
                "period": "2024", "geography": "Examplia", "source": "S1", "quantity_key": "battery_power.ex.2024",
                "excerpt": "installed battery storage in Examplia reached 1,250 MW of power and 3.4 GWh of energy capacity"}
        base.update(kw)
        return {k: v for k, v in base.items() if v is not None}

    def add(self, **kw):
        return ops.add_evidence(self.path, self.data, [self.row(**kw)])

    def pass_all(self):
        ops.verify(self.path, self.data, log=lambda *_: None)
        ops.apply_verdicts(self.data, [
            {"id": e["id"], "value_correct": "yes" if e["kind"] in ("value", "derived") else "na",
             "supported": "yes", "relevant": "yes", "tier_ok": "yes", "note": ""} for e in self.data["evidence"]])

    # --- adding evidence
    def test_valid_row_is_added(self):
        added, errors = self.add()
        self.assertEqual((added, errors), (["E1"], []))

    def test_invented_excerpt_is_refused(self):
        added, errors = self.add(excerpt="Installed battery storage in Examplia reached 1,250 MW at the end of the year 2024.")
        self.assertEqual(added, [])
        self.assertIn("excerpt not found", errors[0][1])

    def test_value_not_in_excerpt_is_refused(self):
        _, errors = self.add(value=1250000, unit="kW")
        self.assertIn("not written in the excerpt", errors[0][1])

    def test_statement_number_must_be_in_excerpt(self):
        _, errors = self.add(kind="text", value=None, unit=None, period=None, geography=None, quantity_key=None,
                             statement="Residential systems hold 70% of installed power.",
                             excerpt="Residential systems accounted for 62% of installed power.")
        self.assertIn("not written in the excerpt", errors[0][1])

    def test_source_needs_a_tier(self):
        self.data["sources"][0].pop("tier")
        _, errors = self.add()
        self.assertIn("no tier", errors[0][1])

    def test_excerpt_survives_line_breaks_and_typographic_quotes(self):
        text = "The plant’s capac-\nity   is “about” 40 MW, the operator said in its yearly report."
        hit = find_excerpt(text, "The plant's capacity is \"about\" 40 MW, the operator said")
        self.assertEqual(hit["result"], "match")

    def test_near_match_never_accepts_a_different_digit(self):
        text = "Background. " * 20 + "At the end of 2024, installed battery storage reached 1,150 MW of power in the country."
        hit = find_excerpt(text, "At the end of 2024, installed battery storage reached 1,250 MW of power in the country.", allow_near=True)
        self.assertEqual(hit["result"], "not_found")
        hit = find_excerpt(text, "At the end of 2024 installed battery storage reached 1,150 MW of power in the country", allow_near=True)
        self.assertEqual(hit["result"], "near_match")

    def test_number_formats(self):
        self.assertIn(1250.0, numbers_in("reached 1,250 MW"))
        self.assertIn(1250.0, numbers_in("reached 1.250 MW"))
        self.assertIn(1250.0, numbers_in("reached 1 250 MW"))
        self.assertIn(3.4, numbers_in("3,4 GWh"))
        # a row of separate numbers must not be glued into one
        row = numbers_in("837 379 2.759 4.896 Ante 2015")
        for v in (837.0, 379.0, 2759.0, 4896.0):
            self.assertIn(v, row)
        self.assertTrue(value_in_text(159, "C ≤ 5 kWh 49.283 159 219"))
        self.assertTrue(value_in_text(1234567.8, "1.234.567,8 euro"))
        self.assertFalse(value_in_text(54, "from 94% in 2025"))

    # --- derived rows and conflicts
    def test_derived_row_is_computed(self):
        self.add()
        self.add(item="Installed battery energy", value=3.4, unit="GWh", quantity_key=None)
        added, errors = ops.add_evidence(self.path, self.data, [
            {"sq": "Q1", "kind": "derived", "item": "Average duration", "calc": "E2 * 1000 / E1", "unit": "hours"}])
        self.assertEqual(errors, [])
        self.assertAlmostEqual(self.data["evidence"][2]["value"], 2.72)

    def test_conflict_needs_a_note(self):
        self.add()
        self.add(source="S2", value=1400, excerpt="the country had 1,400 MW of battery storage connected to the grid")
        self.assertEqual([c["key"] for c in ops.conflicts(self.data)], ["battery_power.ex.2024"])
        self.pass_all()
        self.data["storyline"] = [{"headline": "Capacity is known", "text": "It is {{E1}}.", "evidence": ["E1"]}]
        err, _ = ops.check(self.path, self.data, final=True)
        self.assertTrue(any("conflict" in e for e in err))
        self.data["conflict_notes"]["battery_power.ex.2024"] = "S2 also counts systems under construction."
        err, _ = ops.check(self.path, self.data, final=True)
        self.assertEqual(err, [])

    def test_indirect_source_must_be_traced(self):
        self.add()
        self.data["sources"][0]["tier"] = "news"
        err, _ = ops.check(self.path, self.data)
        self.assertTrue(any("Find the original" in e for e in err))

    # --- verification and status
    def test_status_needs_both_passes(self):
        self.add()
        e = self.data["evidence"][0]
        self.assertEqual(ops.status(self.data, e)[0], "unverified")
        ops.verify(self.path, self.data, log=lambda *_: None)
        self.assertEqual(ops.status(self.data, e)[0], "unverified")       # script alone is not enough
        self.pass_all()
        self.assertEqual(ops.status(self.data, e)[0], "verified")

    def test_changed_source_fails_verification(self):
        self.add()
        with open(self.data["sources"][0]["file"], "w", encoding="utf-8") as f:
            f.write(REPORT.replace("1,250 MW", "1,150 MW"))
        self.pass_all()
        st, why = ops.status(self.data, self.data["evidence"][0])
        self.assertEqual(st, "failed")
        self.assertIn("excerpt not found in the source", why)

    def test_deleted_source_fails_verification(self):
        self.add()
        os.remove(self.data["sources"][0]["file"])
        self.pass_all()
        self.assertEqual(ops.status(self.data, self.data["evidence"][0])[0], "failed")

    def test_verifier_no_fails_the_row_and_needs_a_note(self):
        self.add()
        ops.verify(self.path, self.data, log=lambda *_: None)
        bad = {"id": "E1", "value_correct": "no", "supported": "yes", "relevant": "yes", "tier_ok": "yes", "note": ""}
        with self.assertRaises(Exception):
            ops.apply_verdicts(self.data, [bad])
        ops.apply_verdicts(self.data, [dict(bad, note="The figure is energy, not power.")])
        self.assertEqual(ops.status(self.data, self.data["evidence"][0])[0], "failed")

    def test_update_clears_verification(self):
        self.add()
        self.pass_all()
        ops.update_evidence(self.path, self.data, [{"id": "E1", "scope": "grid-connected"}])
        e = self.data["evidence"][0]
        self.assertEqual(ops.status(self.data, e)[0], "unverified")
        self.assertEqual(e["repairs"], 1)

    def test_derived_row_fails_with_its_input(self):
        self.add()
        ops.add_evidence(self.path, self.data, [{"sq": "Q1", "kind": "derived", "item": "In GW", "calc": "E1 / 1000", "unit": "GW"}])
        ops.verify(self.path, self.data, log=lambda *_: None)
        ops.apply_verdicts(self.data, [
            {"id": "E1", "value_correct": "no", "supported": "yes", "relevant": "yes", "tier_ok": "yes", "note": "wrong year"},
            {"id": "E2", "value_correct": "yes", "supported": "yes", "relevant": "yes", "tier_ok": "yes", "note": ""}])
        self.assertEqual(ops.status(self.data, self.data["evidence"][1])[0], "failed")

    # --- storyline and outputs
    def test_typed_numbers_are_refused_in_the_storyline(self):
        self.add()
        self.data["storyline"] = [{"headline": "Capacity reached 1,250 MW in 2024", "text": "About 60% is residential.", "evidence": ["E1"]}]
        err, _ = ops.check(self.path, self.data)
        msg = " ".join(err)
        self.assertIn("1,250", msg)
        self.assertIn("60", msg)
        self.assertNotIn("2024,", msg)
        self.assertEqual(ops.bare_numbers("By 2030, CO2 and {{E1}} in the H2 case"), [])

    def test_storyline_cannot_cite_unverified_rows(self):
        self.add()
        self.data["storyline"] = [{"headline": "Capacity is known", "text": "It is {{E1}}.", "evidence": ["E1"]}]
        err, _ = ops.check(self.path, self.data, final=True)
        self.assertTrue(any("not verified" in e for e in err))

    def test_build_uses_only_verified_rows(self):
        self.add()
        self.add(source="S2", value=1400, quantity_key=None, item="Battery power incl. construction",
                 excerpt="the country had 1,400 MW of battery storage connected to the grid")
        ops.verify(self.path, self.data, log=lambda *_: None)
        ops.apply_verdicts(self.data, [
            {"id": "E1", "value_correct": "yes", "supported": "yes", "relevant": "yes", "tier_ok": "yes", "note": ""},
            {"id": "E2", "value_correct": "yes", "supported": "yes", "relevant": "no", "tier_ok": "yes", "note": "out of scope"}])
        self.data["storyline"] = [
            {"headline": "Capacity reached {{E1}}", "text": "Measured at the end of 2024.", "evidence": ["E1"]},
            {"headline": "Another count gives {{E2}}", "text": "It includes construction.", "evidence": ["E2"]}]
        d = self.tmp.name
        sm = outputs.build_xlsx(self.data, os.path.join(d, "out.xlsx"))
        omitted = outputs.build_html(self.data, os.path.join(d, "out.html"), "out.xlsx")
        with open(os.path.join(d, "out.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertEqual((sm["verified"], sm["failed"]), (1, 1))
        self.assertEqual(omitted, ["Another count gives {{E2}}"])
        self.assertIn("1,250 MW", page)
        self.assertNotIn("1,400", page)
        import openpyxl
        ws = openpyxl.load_workbook(os.path.join(d, "out.xlsx"))["Evidence"]
        self.assertEqual([ws.cell(r, 2).value for r in (2, 3)], ["Verified", "Failed"])   # failed rows stay in Excel

    def test_workbook_opens_without_excel_repair(self):
        """Every sheet must be one Excel accepts as it is: no selection pointing at a pane that
        does not exist, and a filter that covers exactly the data (header row included)."""
        import re
        import zipfile
        self.add()
        self.data["gaps"] = ["Nothing for 2015."]
        out = os.path.join(self.tmp.name, "out.xlsx")
        outputs.build_xlsx(self.data, out)
        with zipfile.ZipFile(out) as z:
            sheets = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
            self.assertTrue(sheets)
            for n in sheets:
                x = z.read(n).decode("utf-8")
                panes = set(re.findall(r'<pane [^>]*activePane="(\w+)"', x))
                for sel in re.findall(r'<selection [^>]*pane="(\w+)"', x):
                    self.assertIn(sel, panes, f"{n}: selection on pane '{sel}' that does not exist")
                dim = re.search(r'<dimension ref="([^"]+)"', x).group(1)
                for ref in re.findall(r'<autoFilter ref="([^"]+)"', x):
                    self.assertEqual(ref, dim, f"{n}: filter range {ref} differs from the data {dim}")

    def test_packet_hides_the_researchers_notes(self):
        self.add(note="I think this is the best figure")
        self.data["storyline"] = [{"headline": "h", "text": "t", "evidence": ["E1"]}]
        ops.verify(self.path, self.data, log=lambda *_: None)
        blob = json.dumps(ops.packet(self.data))
        self.assertNotIn("best figure", blob)
        self.assertNotIn("storyline", blob)
        self.assertIn("Residential systems accounted for 62%", blob)   # context around the excerpt

    def test_agent_file_carries_the_verifier_brief(self):
        with open(os.path.join(SKILL, "references", "verifier-brief.md"), encoding="utf-8") as f:
            brief = f.read()
        with open(os.path.join(ROOT, "plugin", "agents", "evidence-verifier.md"), encoding="utf-8") as f:
            agent = f.read()
        self.assertTrue(agent.endswith(brief))


if __name__ == "__main__":
    unittest.main()
