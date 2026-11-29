# test/test_infixes.py

import tempfile
import unittest
from typing import Any

from google.protobuf.message_factory import GetMessageClass

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, InfixEdge, InfixPosition, MorphemeRole
from sound_context import Context
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb
from wwformat.container import decode_file

class TestInfixes(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Tagalogish")
        self.language.inventory.set_symbols(["s", "l", "t", "m", "n", "k", "u", "a", "i"])
        self.consonant = self.language.get_class("Consonant")
        self.vowel = self.language.get_class("Vowel")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        self.verb = self.grammar.add_part_of_speech("verb")
        self.noun = self.grammar.add_part_of_speech("noun")
        self.aspect = self.grammar.add_category("aspect", [self.verb])
        self.plain = self.grammar.add_value(self.aspect, "plain")
        self.actor = self.grammar.add_value(self.aspect, "actor focus")
        # sulat "write" takes <um> after its first consonant, which gives sumulat.
        self.sulat = self.root("sulat", "write")
        self.um = self.infix("um", "AV", InfixEdge.AFTER_FIRST, self.consonant)

    def tearDown(self):
        self.temp_dir.cleanup()

    def root(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(entry, self.verb)
        return entry

    def infix(self, form: str, gloss: str, edge: InfixEdge | None=None, phoneme_class=None):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.INFIX)
        if edge is not None:
            self.grammar.set_infix_position(entry, edge, phoneme_class)
        return entry

    def suffix(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.SUFFIX)
        return entry

    def actor_form(self, entry) -> str:
        return str(self.grammar.paradigm(entry)[[self.actor]].form)

    def add_actor_rule(self, affix, condition: Context | None=None):
        return self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [self.actor], affix, condition=condition)

    def round_trip(self):
        self.project.save(self.file)
        return Project.load(self.file).languages[0]

    def test_infix_has_a_position(self):
        self.assertEqual(self.um.infix_position, InfixPosition(InfixEdge.AFTER_FIRST, self.consonant.id))
        self.assertIs(self.grammar.infix_class_of(self.um), self.consonant)
        self.assertEqual(self.grammar.infix_position_text(self.um), "after the first Consonant")
        # Only infixes get one, and the Class has to be in this Language.
        with self.assertRaises(ValueError):
            self.grammar.set_infix_position(self.sulat, InfixEdge.AFTER_FIRST, self.consonant)
        with self.assertRaises(ValueError):
            self.grammar.set_infix_position(self.um, InfixEdge.AFTER_FIRST, None)
        other = self.project.add_language("Other")
        with self.assertRaises(ValueError):
            self.grammar.set_infix_position(self.um, InfixEdge.AFTER_FIRST, other.get_class("Vowel"))
        self.assertIs(self.grammar.infix_class_of(self.um), self.consonant)
        # An edge of None takes it off, and so does making it something other than an infix.
        self.grammar.set_infix_position(self.um, None)
        self.assertIsNone(self.um.infix_position)
        self.assertEqual(self.grammar.infix_position_text(self.um), "")
        self.grammar.set_infix_position(self.um, InfixEdge.BEFORE_LAST, self.vowel)
        self.lexicon.set_morpheme_role(self.um, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.assertIsNone(self.um.infix_position)

    def test_inflection_rule_puts_an_infix_into_the_root(self):
        rule = self.add_actor_rule(self.um)
        self.assertTrue(self.grammar.can_attach(self.um))
        self.assertEqual(self.actor_form(self.sulat), "sumulat")
        self.assertEqual(self.grammar.paradigm(self.sulat)[[self.actor]].rules, (rule,))
        self.assertEqual(str(self.grammar.paradigm(self.sulat)[[self.plain]].form), "sulat")

    def test_every_edge(self):
        # Each edge goes on one side of the first or last sound in the Class.
        for edge, form in ((InfixEdge.AFTER_FIRST, "suumlat"), (InfixEdge.BEFORE_FIRST, "sumulat"),
                           (InfixEdge.AFTER_LAST, "sulaumt"), (InfixEdge.BEFORE_LAST, "sulumat")):
            with self.subTest(edge=edge):
                infix = self.infix("um", "X", edge, self.vowel)
                self.assertEqual(str(self.grammar.derived_form(self.sulat, self.grammar.add_derivation_rule(self.verb, self.noun, infix))), form)

    def test_condition_is_checked_around_the_insertion_spot(self):
        # <um> only goes in before a vowel, and <in> takes over otherwise, the same as two shapes of a suffix.
        inn = self.infix("in", "AV2", InfixEdge.AFTER_FIRST, self.consonant)
        self.add_actor_rule(self.um, Context(None, self.vowel))
        self.add_actor_rule(inn)
        self.assertEqual(self.actor_form(self.sulat), "sumulat")
        # In /stak/ the first consonant is followed by another one, so <um> doesn't fit and <in> goes in.
        stak = self.root("stak", "stab")
        self.assertEqual(self.actor_form(stak), "sintak")
        # The before side is the sound the infix goes after.
        after_s = self.infix("a", "Y", InfixEdge.AFTER_FIRST, self.consonant)
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, after_s, Context(self.language.inventory.get("s"), None))
        self.assertEqual(str(self.grammar.derived_form(stak, rule)), "satak")
        with self.assertRaises(ValueError):
            self.grammar.derived_form(self.root("lat", "Z"), rule)

    def test_no_insertion_spot_means_the_rule_does_not_apply(self):
        # /ai/ has no consonant to go after, so its Paradigm still builds, just without the infix.
        self.add_actor_rule(self.um)
        ai = self.root("ai", "vowels only")
        self.assertEqual(self.actor_form(ai), "ai")
        self.assertEqual(self.grammar.paradigm(ai)[[self.actor]].rules, ())
        # An infix with no position goes nowhere either.
        self.grammar.set_infix_position(self.um, None)
        self.assertEqual(self.actor_form(self.sulat), "sulat")
        # Derivation says why instead, since there's no later rule to fall back on.
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.um)
        with self.assertRaisesRegex(ValueError, "no infix position"):
            self.grammar.derived_form(self.sulat, rule)
        self.grammar.set_infix_position(self.um, InfixEdge.AFTER_FIRST, self.consonant)
        with self.assertRaisesRegex(ValueError, "after the first Consonant"):
            self.grammar.derived_form(ai, rule)

    def test_removed_class_means_nowhere_to_go(self):
        nasal_ish = self.language.add_class("Liquidish")
        nasal_ish.add("l")
        infix = self.infix("i", "X", InfixEdge.BEFORE_FIRST, nasal_ish)
        self.add_actor_rule(infix)
        self.assertEqual(self.actor_form(self.sulat), "suilat")
        self.language.remove_class(nasal_ish)
        self.assertIsNone(self.grammar.infix_class_of(infix))
        self.assertEqual(self.actor_form(self.sulat), "sulat")
        # It's saved without a position then.
        self.assertIsNone(self.round_trip().lexicon.get(infix.id).infix_position)

    def test_infix_only_goes_into_the_root(self):
        # A prefix put on first isn't part of the Root, so the infix still goes after the Root's first consonant.
        prefix = self.lexicon.add("ka", ["PFX"])
        self.lexicon.set_morpheme_role(prefix, MorphemeRole.AFFIX, AffixType.PREFIX)
        tense = self.grammar.add_category("tense", [self.verb])
        past = self.grammar.add_value(tense, "past")
        verb_class = self.grammar.default_inflection_class(self.verb)
        self.grammar.add_inflection_rule(verb_class, [past], prefix)
        self.add_actor_rule(self.um)
        self.assertEqual(str(self.grammar.paradigm(self.sulat)[[self.actor, past]].form), "kasumulat")
        # A Root change after the infix still finds the Root's own sounds, which moved along.
        self.grammar.add_root_change_rule(verb_class, [self.actor, past], "t", "n")
        self.assertEqual(str(self.grammar.paradigm(self.sulat)[[self.actor, past]].form), "kasumulan")

    def test_derivation_attaches_an_infix(self):
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.um)
        derived = self.grammar.derive(self.sulat, rule, ["writer"])
        self.assertEqual(str(derived.form), "sumulat")
        self.assertEqual(self.lexicon.morphemes_of(derived), [self.sulat, self.um])
        # Editing a rule to an infix works too.
        other = self.grammar.add_derivation_rule(self.verb, self.noun, self.suffix("n", "NMLZ"))
        self.grammar.set_affix(other, self.um)
        self.assertEqual(str(self.grammar.derived_form(self.sulat, other)), "sumulat")

    def test_position_round_trips(self):
        self.grammar.set_infix_position(self.um, InfixEdge.BEFORE_LAST, self.vowel)
        no_position = self.infix("in", "X")
        self.add_actor_rule(self.um)
        language = self.round_trip()
        um = language.lexicon.get(self.um.id)
        sulat = language.lexicon.get(self.sulat.id)
        assert um is not None and sulat is not None
        self.assertEqual(um.infix_position, InfixPosition(InfixEdge.BEFORE_LAST, self.vowel.id))
        self.assertIs(language.grammar.infix_class_of(um), language.get_class("Vowel"))
        self.assertIsNone(language.lexicon.get(no_position.id).infix_position)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(str(language.grammar.paradigm(sulat)[[self.actor.id]].form), "sulumat")

    def test_user_class_round_trips(self):
        liquids = self.language.add_class("Liquid")
        liquids.add("l")
        self.grammar.set_infix_position(self.um, InfixEdge.AFTER_FIRST, liquids)
        language = self.round_trip()
        um = language.lexicon.get(self.um.id)
        assert um is not None
        self.assertEqual(language.grammar.infix_class_of(um).name, "Liquid")  # pyright: ignore[reportOptionalMemberAccess]

    def test_old_files_load_without_a_position(self):
        # Files from before infix positions leave both fields out.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for record in contents._records[ChunkType.ENTRIES].values():
            record.ClearField("infix_edge")
            record.ClearField("infix_class_id")
        contents.write(self.file)
        language = Project.load(self.file).languages[0]
        self.assertIsNone(language.lexicon.get(self.um.id).infix_position)

    def test_bad_class_is_corrupt(self):
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.ENTRIES][self.um.id].infix_class_id = 999999  # pyright: ignore[reportAttributeAccessIssue]  The records are typed as plain Messages.
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_setting_a_position_saves_a_patch(self):
        self.project.save(self.file)
        with open(self.file, "rb") as f_in:
            before = f_in.read()
        self.grammar.set_infix_position(self.um, InfixEdge.BEFORE_FIRST, self.vowel)
        self.project.save()
        with open(self.file, "rb") as f_in:
            after = f_in.read()
        # The save appends a patch with just the infix's Entry in it, instead of rewriting the file.
        self.assertTrue(after.startswith(before))
        chunks = decode_file(after).chunks
        self.assertEqual(chunks[-1].type_id, ChunkType.PATCH)
        # NOTE: the generated protobuf module has no type stubs, so we look the Patch message up by name.
        message: Any = GetMessageClass(pb.DESCRIPTOR.message_types_by_name["Patch"])()
        message.ParseFromString(chunks[-1].payload)
        self.assertEqual([ChunkType(u.table) for u in message.upserts], [ChunkType.ENTRIES])
        loaded = Project.load(self.file).languages[0].lexicon.get(self.um.id)
        self.assertEqual(loaded.infix_position, InfixPosition(InfixEdge.BEFORE_FIRST, self.vowel.id))

if __name__ == "__main__":
    unittest.main()
