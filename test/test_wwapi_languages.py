# test/test_wwapi_languages.py

import json
import sys
import tempfile
import unittest
from typing import Any
from os import path

sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

import wwapi
from wwapi import Invalid, NotFound
from wwapi.mcp_server import Server

class SoundsCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "sounds.wwproj")
        self.ww = wwapi.new("Sounds", self.file)
        self.ww.add_language("Proto-Sea", "proto-language", "Spoken on the coast")
        self.ww.set_phonemes("Proto-Sea", ["p", "t", "k", "a", "i", "u"])

    def tearDown(self):
        self.temp_dir.cleanup()

class TestLanguages(SoundsCase):
    def test_add_language_makes_a_root_language(self):
        language = self.ww.language("Proto-Sea")
        self.assertEqual(language["kind"], "proto-language")
        self.assertEqual(language["description"], "Spoken on the coast")
        self.assertEqual(language["parents"], [])

    def test_a_mutation_says_which_languages_are_out_of_date(self):
        result = self.ww.add_daughter("Proto-Sea", "Sea", "language")
        self.assertEqual(result["name"], "Sea")
        self.assertEqual(result["out_of_date_languages"], ["Sea"])
        json.dumps(result)

    def test_add_daughter_links_it_and_copies_the_phonemes(self):
        self.ww.add_daughter("Proto-Sea", "Sea", "dialect", "The island dialect")
        sea = self.ww.language("Sea")
        self.assertEqual(sea["parents"], ["Proto-Sea"])
        self.assertEqual(sea["kind"], "dialect")
        self.assertEqual(sea["description"], "The island dialect")
        self.assertEqual(sea["phonemes"], ["p", "t", "k", "a", "i", "u"])
        self.assertEqual(self.ww.language("Proto-Sea")["daughters"], ["Sea"])

    def test_an_unknown_kind_lists_the_kinds(self):
        with self.assertRaises(Invalid) as caught:
            self.ww.add_language("Elvish", "fairy")
        self.assertIn("proto-language", str(caught.exception))

    def test_a_blank_name_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.add_language("  ")

    def test_link_adds_a_second_parent(self):
        self.ww.add_language("Trade")
        self.ww.add_daughter("Proto-Sea", "Creole", "creole")
        link = self.ww.link("Trade", "Creole")
        self.assertEqual(link["parent"], "Trade")
        self.assertEqual(link["daughter"], "Creole")
        self.assertEqual(link["changes"], [])
        self.assertEqual(self.ww.language("Creole")["parents"], ["Proto-Sea", "Trade"])

    def test_link_refuses_a_loop(self):
        self.ww.add_daughter("Proto-Sea", "Sea")
        with self.assertRaises(Invalid):
            self.ww.link("Sea", "Proto-Sea")

    def test_unlink_detaches_the_daughter_keeping_its_entries(self):
        self.ww.add_daughter("Proto-Sea", "Sea")
        self.ww.project.languages[0].lexicon.add("pata", ["fish"])
        self.ww.project.recalculate(self.ww.project.languages[1])
        result = self.ww.unlink("Proto-Sea", "Sea")
        self.assertEqual(result["ordinary"], 1)
        sea = self.ww.language("Sea")
        self.assertEqual(sea["parents"], [])
        self.assertEqual(sea["entries"], 1)

    def test_unlink_needs_a_link(self):
        self.ww.add_language("Other")
        with self.assertRaises(NotFound):
            self.ww.unlink("Proto-Sea", "Other")

    def test_set_language_edits_its_settings(self):
        self.ww.set_language("Proto-Sea", kind="language", description="Inland now", stress="penultimate", rename="Old Sea")
        language = self.ww.language("Old Sea")
        self.assertEqual(language["kind"], "language")
        self.assertEqual(language["description"], "Inland now")
        self.assertEqual(language["stress"], "penultimate")
        self.ww.set_language("Old Sea", stress="none")
        self.assertIsNone(self.ww.language("Old Sea")["stress"])

    def test_set_language_refuses_an_unknown_stress_rule(self):
        with self.assertRaises(Invalid) as caught:
            self.ww.set_language("Proto-Sea", stress="sometimes")
        self.assertIn("penultimate", str(caught.exception))

    def test_rename_refuses_a_name_another_language_has(self):
        self.ww.add_language("Land")
        with self.assertRaises(Invalid):
            self.ww.set_language("Land", rename="Proto-Sea")

class TestSounds(SoundsCase):
    def test_set_phonemes_replaces_the_inventory(self):
        self.ww.set_phonemes("Proto-Sea", ["m", "a"])
        # Phonemes it already had keep their place, and new ones go on the end.
        self.assertEqual(self.ww.language("Proto-Sea")["phonemes"], ["a", "m"])

    def test_add_and_remove_a_phoneme(self):
        self.ww.add_phoneme("Proto-Sea", "s")
        self.assertIn("s", self.ww.language("Proto-Sea")["phonemes"])
        self.ww.remove_phoneme("Proto-Sea", "s")
        self.assertNotIn("s", self.ww.language("Proto-Sea")["phonemes"])

    def test_a_symbol_that_isnt_ipa_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.add_phoneme("Proto-Sea", "7")
        with self.assertRaises(Invalid):
            self.ww.set_phonemes("Proto-Sea", ["a", "7"])

    def test_removing_a_phoneme_that_isnt_there_is_not_found(self):
        with self.assertRaises(NotFound):
            self.ww.remove_phoneme("Proto-Sea", "s")

    def test_classes(self):
        # The Language already has default Classes like Stop and Fricative, so these are the user's own.
        self.ww.add_class("Proto-Sea", "Hard", "Hd", ["p", "t", "k"])
        hard = next(c for c in self.ww.language("Proto-Sea")["classes"] if c["name"] == "Hard")
        self.assertEqual(hard, {"name": "Hard", "label": "Hd", "phonemes": ["p", "t", "k"]})
        self.ww.set_class("Proto-Sea", "Hd", rename="Harsh", label="Hs", phonemes=["p", "t"])
        harsh = next(c for c in self.ww.language("Proto-Sea")["classes"] if c["name"] == "Harsh")
        self.assertEqual(harsh, {"name": "Harsh", "label": "Hs", "phonemes": ["p", "t"]})
        self.ww.remove_class("Proto-Sea", "Harsh")
        self.assertNotIn("Harsh", [c["name"] for c in self.ww.language("Proto-Sea")["classes"]])

    def test_a_class_name_another_class_has_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.add_class("Proto-Sea", "Stop")

    def test_a_class_with_a_phoneme_not_in_the_inventory_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.add_class("Proto-Sea", "Hissing", "Hi", ["s"])
        # Nothing was added.
        self.assertNotIn("Hissing", [c["name"] for c in self.ww.language("Proto-Sea")["classes"]])

    def test_default_classes_cant_be_removed(self):
        vowel = next(c for c in self.ww.language("Proto-Sea")["classes"] if c["label"] == "V")
        with self.assertRaises(Invalid):
            self.ww.remove_class("Proto-Sea", vowel["name"])

    def test_syllable_structures(self):
        self.ww.add_syllable_structure("Proto-Sea", "(C)V")
        self.assertEqual(self.ww.language("Proto-Sea")["syllable_structures"], ["(C)V"])
        with self.assertRaises(Invalid):
            self.ww.add_syllable_structure("Proto-Sea", "(C")
        self.ww.remove_syllable_structure("Proto-Sea", "(C)V")
        self.assertEqual(self.ww.language("Proto-Sea")["syllable_structures"], [])

    def test_length_and_frequency(self):
        self.assertFalse(self.ww.language("Proto-Sea")["length"])
        self.assertTrue(self.ww.set_language("Proto-Sea", length=True)["length"])
        structure = self.ww.add_syllable_structure("Proto-Sea", "(C)V", long_positions=[1])
        self.assertEqual((structure["long_positions"], structure["frequency"]), ([1], None))
        structure = self.ww.set_syllable_structure("Proto-Sea", "(C)V", new_notation="(C)V(C)", frequency=0.05)
        self.assertEqual((structure["notation"], structure["long_positions"], structure["frequency"]), ("(C)V(C)", [1], 0.05))
        # A mistake leaves everything as it was.
        mistakes: list[dict[str, Any]] = [{"long_positions": [7]}, {"new_notation": "CV", "frequency": -1}, {"new_notation": "C"}]
        for bad in mistakes:
            with self.assertRaises(Invalid):
                self.ww.set_syllable_structure("Proto-Sea", "(C)V(C)", **bad)
        with self.assertRaises(Invalid):
            self.ww.add_syllable_structure("Proto-Sea", "V", long_positions=[1])
        rules = self.ww.phonotactics("Proto-Sea")
        self.assertTrue(rules["length"])
        self.assertEqual(rules["syllable_structures"],
                         [{"notation": "(C)V(C)", "long_positions": [1], "frequency": 0.05, "problem": None}])
        with self.assertRaises(NotFound):
            self.ww.set_syllable_structure("Proto-Sea", "CCV")

    def test_constraints(self):
        self.ww.add_syllable_structure("Proto-Sea", "(C)V(C)")
        ban = self.ww.add_constraint("Proto-Sea", ["t"], part="coda", position="non-last")
        self.assertEqual(ban["text"], "ban t in coda of any syllable except the last")
        limit = self.ww.add_constraint("Proto-Sea", ["C", "Vowel"], mode="limit", allowed=[["t", "V"], ["k", "a"]])
        self.assertEqual((limit["sequence"], limit["allowed"]), (["C", "V"], [["t", "V"], ["k", "a"]]))
        match = self.ww.add_constraint("Proto-Sea", ["C"], mode="match", part="coda", feature="phoneme", target="C", target_part="onset")
        self.assertEqual((match["feature"], match["target"], match["target_part"]), ("phoneme", "C", "onset"))
        self.assertEqual([c["id"] for c in self.ww.phonotactics("Proto-Sea")["constraints"]], [ban["id"], limit["id"], match["id"]])
        self.assertFalse(self.ww.set_constraint("Proto-Sea", ban["id"], False)["enabled"])
        self.ww.remove_constraint("Proto-Sea", limit["id"])
        self.assertEqual([c["enabled"] for c in self.ww.phonotactics("Proto-Sea")["constraints"]], [False, True])
        with self.assertRaises(NotFound):
            self.ww.remove_constraint("Proto-Sea", limit["id"])

    def test_constraint_mistakes(self):
        mistakes: list[dict[str, Any]] = [{"sequence": []}, {"sequence": ["ʒ"]}, {"sequence": ["t"], "mode": "limit"}, {"sequence": ["t"], "position": "second"},
                    {"sequence": ["t", "a"], "mode": "match"}, {"sequence": ["t"], "allowed": [["t"]]}, {"sequence": ["t"], "target": "a"}]
        for bad in mistakes:
            with self.assertRaises(Invalid, msg=str(bad)):
                self.ww.add_constraint("Proto-Sea", **bad)
        self.assertEqual(self.ww.phonotactics("Proto-Sea")["constraints"], [])

    def test_allophone_rules_take_phonemes_classes_and_word_boundaries(self):
        vowel = next(c for c in self.ww.language("Proto-Sea")["classes"] if c["label"] == "V")["name"]
        rule = self.ww.add_allophone_rule("Proto-Sea", "t", "ɾ", before=vowel, after=vowel)
        self.assertEqual(rule["allophone"], "ɾ")
        self.ww.add_allophone_rule("Proto-Sea", "k", "q", after="#")
        rules = self.ww.language("Proto-Sea")["allophone_rules"]
        self.assertEqual([(r["phoneme"], r["allophone"], r["before"], r["after"]) for r in rules],
                         [("t", "ɾ", vowel, vowel), ("k", "q", None, "#")])
        self.ww.remove_allophone_rule("Proto-Sea", rules[0]["id"])
        self.assertEqual(len(self.ww.language("Proto-Sea")["allophone_rules"]), 1)

    def test_an_allophone_rule_for_a_missing_phoneme_is_invalid(self):
        with self.assertRaises(Invalid):
            self.ww.add_allophone_rule("Proto-Sea", "s", "z")

class TestFamilyTree(SoundsCase):
    def setUp(self):
        super().setUp()
        self.ww.add_daughter("Proto-Sea", "Sea")
        self.ww.add_language("Trade")
        self.ww.add_daughter("Sea", "Creole", "creole")
        self.ww.link("Trade", "Creole")

    def test_json_has_every_language_and_link(self):
        tree = self.ww.family_tree("json")
        self.assertEqual([node["name"] for node in tree["languages"]], ["Proto-Sea", "Sea", "Trade", "Creole"])
        self.assertEqual([(link["parent"], link["daughter"]) for link in tree["links"]],
                         [("Proto-Sea", "Sea"), ("Sea", "Creole"), ("Trade", "Creole")])
        self.assertEqual(tree["roots"], ["Proto-Sea", "Trade"])

    def test_mermaid_draws_the_graph(self):
        mermaid = self.ww.family_tree()["mermaid"]
        self.assertTrue(mermaid.startswith("graph TD"))
        ids = {language.name: language.id for language in self.ww.project.languages}
        self.assertIn(f'L{ids["Proto-Sea"]}["Proto-Sea', mermaid)
        self.assertIn(f'L{ids["Sea"]}["Sea"]', mermaid)
        self.assertIn(f"L{ids['Trade']} --> L{ids['Creole']}", mermaid)

class TestMcpSaving(SoundsCase):
    def call(self, server: Server, tool: str, **arguments) -> dict:
        response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}})
        assert response is not None
        return response["result"]

    def test_a_mutating_tool_saves_unless_told_not_to(self):
        self.ww.save()
        server = Server(self.ww)
        result = self.call(server, "ww_add_language", name="Land", save=False)
        self.assertFalse(result["isError"])
        self.assertNotIn("Land", wwapi.open(self.file).summary()["languages"])
        result = self.call(server, "ww_add_language", name="Hills")
        self.assertEqual(result["structuredContent"]["saved"], self.file)
        self.assertEqual(wwapi.open(self.file).summary()["languages"], ["Proto-Sea", "Land", "Hills"])

    def test_the_save_argument_is_in_the_schema_of_mutating_tools_only(self):
        server = Server(self.ww)
        tools = {tool["name"]: tool for tool in server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}  # type: ignore[index]
        self.assertIn("save", tools["ww_add_language"]["inputSchema"]["properties"])
        self.assertNotIn("save", tools["ww_language"]["inputSchema"]["properties"])
        self.assertEqual(tools["ww_add_language"]["inputSchema"]["properties"]["kind"]["default"], "language")

    def test_arguments_of_the_wrong_type_are_an_error_before_anything_changes(self):
        server = Server(self.ww)
        result = self.call(server, "ww_add_entry", language="Proto-Sea", form="ta", glosses="dog", save=False)
        self.assertTrue(result["isError"])
        self.assertIn("glosses", result["content"][0]["text"])
        self.assertEqual(self.ww.entries("Proto-Sea"), [])
        self.assertTrue(self.call(server, "ww_add_language", name=123, save=False)["isError"])
        self.assertTrue(self.call(server, "ww_add_language", name="Land", save="false")["isError"])
        self.assertNotIn("Land", self.ww.summary()["languages"])

class TestNames(SoundsCase):
    def test_a_name_of_only_digits_is_found_when_no_id_matches(self):
        self.ww.add_language("1066")
        self.assertEqual(self.ww.language("1066")["name"], "1066")
        proto_sea = self.ww.language("Proto-Sea")
        self.assertEqual(self.ww.language(str(proto_sea["id"]))["name"], "Proto-Sea")

if __name__ == "__main__":
    unittest.main()
