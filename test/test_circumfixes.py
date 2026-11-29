# test/test_circumfixes.py

import tempfile
import unittest
from typing import Any

from google.protobuf.message_factory import GetMessageClass

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, Form, MorphemeRole
from sound_context import Context
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb
from wwformat.container import decode_file

class TestCircumfixes(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Germanish")
        self.language.inventory.set_symbols(["s", "p", "l", "r", "n", "g", "t", "k", "i", "e", "a", "o"])
        self.vowel = self.language.get_class("Vowel")
        self.grammar = self.language.grammar
        self.lexicon = self.language.lexicon
        self.verb = self.grammar.add_part_of_speech("verb")
        self.noun = self.grammar.add_part_of_speech("noun")
        self.form_category = self.grammar.add_category("form", [self.verb])
        self.plain = self.grammar.add_value(self.form_category, "plain")
        self.participle = self.grammar.add_value(self.form_category, "participle")
        # spil "play" takes ge-…-t, which gives gespilt, like German spielen and gespielt.
        self.spil = self.root("spil", "play")
        self.get = self.circumfix("ge", "t", "PTCP")

    def tearDown(self):
        self.temp_dir.cleanup()

    def root(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.ROOT)
        self.grammar.set_part_of_speech(entry, self.verb)
        return entry

    def circumfix(self, front: str, back: str, gloss: str):
        entry = self.lexicon.add(front + back, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.CIRCUMFIX)
        self.lexicon.set_circumfix_split(entry, len(front))
        return entry

    def unsplit(self, form: str, gloss: str):
        entry = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(entry, MorphemeRole.AFFIX, AffixType.CIRCUMFIX)
        return entry

    def participle_form(self, entry) -> str:
        return str(self.grammar.paradigm(entry)[[self.participle]].form)

    def add_participle_rule(self, affix, condition: Context | None=None):
        return self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [self.participle], affix, condition=condition)

    def round_trip(self):
        self.project.save(self.file)
        return Project.load(self.file).languages[0]

    def parts(self, entry) -> tuple[str, str] | None:
        parts = entry.circumfix_parts
        return None if parts is None else (str(parts[0]), str(parts[1]))

    def test_circumfix_has_a_front_and_back_part(self):
        self.assertEqual(self.get.circumfix_split, 2)
        self.assertEqual(self.parts(self.get), ("ge", "t"))
        # Setting the parts sets the Form too.
        self.lexicon.set_circumfix_parts(self.get, "ge", "et")
        self.assertEqual(str(self.get.form), "geet")
        self.assertEqual(self.parts(self.get), ("ge", "et"))
        self.lexicon.set_circumfix_parts(self.get, Form(["g", "e"]), Form(["t"]))
        self.assertEqual(self.parts(self.get), ("ge", "t"))
        # None takes the split off.
        self.lexicon.set_circumfix_split(self.get, None)
        self.assertIsNone(self.get.circumfix_split)
        self.assertIsNone(self.get.circumfix_parts)

    def test_bad_splits_are_refused(self):
        # Both parts need a sound, and only circumfixes split. Nothing changes then.
        for split in (0, 3, 4, -1):
            with self.subTest(split=split), self.assertRaises(ValueError):
                self.lexicon.set_circumfix_split(self.get, split)
        with self.assertRaises(ValueError):
            self.lexicon.set_circumfix_parts(self.get, "", "get")
        with self.assertRaises(ValueError):
            self.lexicon.set_circumfix_parts(self.get, "get", "")
        with self.assertRaises(ValueError):
            self.lexicon.set_circumfix_split(self.spil, 2)
        with self.assertRaises(ValueError):
            self.lexicon.set_circumfix_parts(self.spil, "sp", "il")
        self.assertEqual(str(self.spil.form), "spil")
        self.assertEqual(self.parts(self.get), ("ge", "t"))

    def test_split_goes_with_the_role_and_the_form(self):
        # A new Form keeps the split if it still leaves a sound in each part.
        self.lexicon.edit(self.get, form="gest")
        self.assertEqual(self.parts(self.get), ("ge", "st"))
        # It's dropped if it doesn't, so it's flagged for splitting again.
        self.lexicon.edit(self.get, form="ge")
        self.assertIsNone(self.get.circumfix_split)
        # Making it anything else drops it too.
        self.lexicon.set_circumfix_parts(self.get, "ge", "t")
        self.lexicon.set_morpheme_role(self.get, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.assertIsNone(self.get.circumfix_split)

    def test_inflection_rule_wraps_the_form(self):
        rule = self.add_participle_rule(self.get)
        self.assertTrue(self.grammar.can_attach(self.get))
        self.assertEqual(self.participle_form(self.spil), "gespilt")
        self.assertEqual(self.grammar.paradigm(self.spil)[[self.participle]].rules, (rule,))
        self.assertEqual(str(self.grammar.paradigm(self.spil)[[self.plain]].form), "spil")

    def test_condition_is_checked_at_both_edges(self):
        # The before side is checked just before the back part, so ge-…-et takes over after /t/, like German gerettet.
        t = self.language.inventory.get("t")
        self.add_participle_rule(self.circumfix("ge", "et", "PTCP2"), Context(t, None))
        self.add_participle_rule(self.get)
        self.assertEqual(self.participle_form(self.root("ret", "save")), "geretet")
        self.assertEqual(self.participle_form(self.spil), "gespilt")
        # The after side is checked just after the front part, so g-…-t only wraps Forms that start with a vowel here.
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.circumfix("g", "t", "X"), Context(None, self.vowel))
        self.assertEqual(str(self.grammar.derived_form(self.root("arbeit", "work"), rule)), "garbeitt")
        with self.assertRaisesRegex(ValueError, "condition"):
            self.grammar.derived_form(self.spil, rule)
        # Both sides at once have to match at their own edges.
        both = self.grammar.add_derivation_rule(self.verb, self.noun, self.get, Context(self.language.inventory.get("l"), self.vowel))
        self.assertEqual(str(self.grammar.derived_form(self.root("ol", "Y"), both)), "geolt")
        with self.assertRaises(ValueError):
            self.grammar.derived_form(self.spil, both)
        with self.assertRaises(ValueError):
            self.grammar.derived_form(self.root("ok", "Z"), both)

    def test_unsplit_circumfix_does_not_apply(self):
        # A circumfix from an old file has no split, so the Paradigm still builds, just without it.
        unsplit = self.unsplit("get", "PTCP")
        self.add_participle_rule(unsplit)
        self.assertTrue(self.grammar.can_attach(unsplit))
        self.assertEqual(self.participle_form(self.spil), "spil")
        self.assertEqual(self.grammar.paradigm(self.spil)[[self.participle]].rules, ())
        # Derivation says why instead, since there's no later rule to fall back on.
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, unsplit)
        with self.assertRaisesRegex(ValueError, "isn't split"):
            self.grammar.derived_form(self.spil, rule)
        # Once it's split, it works.
        self.lexicon.set_circumfix_split(unsplit, 2)
        self.assertEqual(self.participle_form(self.spil), "gespilt")

    def test_root_is_tracked_inside_a_circumfix(self):
        # A suffix put on first ends up inside the circumfix.
        en = self.lexicon.add("en", ["INF"])
        self.lexicon.set_morpheme_role(en, MorphemeRole.AFFIX, AffixType.SUFFIX)
        number = self.grammar.add_category("number", [self.verb])
        plural = self.grammar.add_value(number, "plural")
        verb_class = self.grammar.default_inflection_class(self.verb)
        self.grammar.add_inflection_rule(verb_class, [plural], en)
        self.add_participle_rule(self.get)
        self.assertEqual(str(self.grammar.paradigm(self.spil)[[self.participle, plural]].form), "gespilent")
        # A Root change after the circumfix still finds the Root's own sounds, which the front part pushed along.
        self.grammar.add_root_change_rule(verb_class, [self.participle, plural], "i", "a")
        self.assertEqual(str(self.grammar.paradigm(self.spil)[[self.participle, plural]].form), "gespalent")
        # The circumfix's own /e/ isn't the Root's, so an e → o change leaves it alone.
        # /ret/ has no /i/, so i → a doesn't apply to it and this alternative is used instead.
        self.grammar.add_root_change_rule(verb_class, [self.participle, plural], "e", "o")
        ret = self.root("ret", "save")
        self.assertEqual(str(self.grammar.paradigm(ret)[[self.participle, plural]].form), "gerotent")

    def test_derivation_attaches_a_circumfix(self):
        rule = self.grammar.add_derivation_rule(self.verb, self.noun, self.get)
        derived = self.grammar.derive(self.spil, rule, ["played"])
        self.assertEqual(str(derived.form), "gespilt")
        # It's listed after the Morphemes it wraps.
        self.assertEqual(self.lexicon.morphemes_of(derived), [self.spil, self.get])
        # Editing a rule to a circumfix works too.
        suffix = self.lexicon.add("n", ["NMLZ"])
        self.lexicon.set_morpheme_role(suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        other = self.grammar.add_derivation_rule(self.verb, self.noun, suffix)
        self.grammar.set_affix(other, self.get)
        self.assertEqual(str(self.grammar.derived_form(self.spil, other)), "gespilt")

    def test_parts_round_trip(self):
        self.lexicon.set_circumfix_parts(self.get, "g", "et")
        unsplit = self.unsplit("ka", "X")
        self.add_participle_rule(self.get)
        language = self.round_trip()
        get = language.lexicon.get(self.get.id)
        spil = language.lexicon.get(self.spil.id)
        assert get is not None and spil is not None
        self.assertEqual(self.parts(get), ("g", "et"))
        self.assertIsNone(language.lexicon.get(unsplit.id).circumfix_split)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertIsNone(spil.circumfix_split)
        self.assertEqual(str(language.grammar.paradigm(spil)[[self.participle.id]].form), "gspilet")

    def test_old_files_load_unsplit(self):
        # Files from before circumfix parts leave the split out, so their circumfixes are flagged for you to split by hand.
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        for record in contents._records[ChunkType.ENTRIES].values():
            record.ClearField("circumfix_split")
        contents.write(self.file)
        loaded = Project.load(self.file).languages[0].lexicon.get(self.get.id)
        assert loaded is not None
        self.assertEqual(loaded.affix_type, AffixType.CIRCUMFIX)
        self.assertEqual(str(loaded.form), "get")
        self.assertIsNone(loaded.circumfix_split)

    def test_split_on_something_else_is_ignored(self):
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        contents._records[ChunkType.ENTRIES][self.spil.id].circumfix_split = 2  # pyright: ignore[reportAttributeAccessIssue]  The records are typed as plain Messages.
        contents.write(self.file)
        self.assertIsNone(Project.load(self.file).languages[0].lexicon.get(self.spil.id).circumfix_split)  # pyright: ignore[reportOptionalMemberAccess]

    def test_split_past_the_form_is_corrupt(self):
        for split in (3, 9):
            with self.subTest(split=split):
                self.project.save(self.file)
                contents = FileContents.read(self.file)
                contents._records[ChunkType.ENTRIES][self.get.id].circumfix_split = split  # pyright: ignore[reportAttributeAccessIssue]  The records are typed as plain Messages.
                contents.write(self.file)
                with self.assertRaises(CorruptFileError):
                    Project.load(self.file)

    def test_splitting_saves_a_patch(self):
        self.project.save(self.file)
        with open(self.file, "rb") as f_in:
            before = f_in.read()
        self.lexicon.set_circumfix_split(self.get, 1)
        self.project.save()
        with open(self.file, "rb") as f_in:
            after = f_in.read()
        # The save appends a patch with just the circumfix's Entry in it, instead of rewriting the file.
        self.assertTrue(after.startswith(before))
        chunks = decode_file(after).chunks
        self.assertEqual(chunks[-1].type_id, ChunkType.PATCH)
        # NOTE: the generated protobuf module has no type stubs, so we look the Patch message up by name.
        message: Any = GetMessageClass(pb.DESCRIPTOR.message_types_by_name["Patch"])()
        message.ParseFromString(chunks[-1].payload)
        self.assertEqual([ChunkType(u.table) for u in message.upserts], [ChunkType.ENTRIES])
        loaded = Project.load(self.file).languages[0].lexicon.get(self.get.id)
        assert loaded is not None
        self.assertEqual(self.parts(loaded), ("g", "et"))

if __name__ == "__main__":
    unittest.main()
