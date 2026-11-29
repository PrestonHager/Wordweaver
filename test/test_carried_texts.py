# test/test_carried_texts.py
# Carrying Texts into daughter Languages on Recalculation (#107).

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from carried_texts import carry_token, carry_values, inherited_entries, value_origins
from descent_fingerprint import text_inputs
from grammar_exception import GrammarContent
from lexicon import AffixType, MorphemeRole
from texts import PunctuationToken, UnknownWordToken, WordToken
from wordweaver_project import LanguageKind, Project
from wwformat import ChunkType, CorruptFileError, FileContents

class CarriedTextsCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["f", "k", "t", "o", "a", "i", "m", "r"])
        grammar = self.proto.grammar
        self.noun = grammar.add_part_of_speech("Noun")
        self.number = grammar.add_category("Number", [self.noun])
        self.singular = grammar.add_value(self.number, "singular")
        self.plural = grammar.add_value(self.number, "plural")
        self.plural_suffix = self.proto.lexicon.add("i", ["PL"])
        self.proto.lexicon.set_morpheme_role(self.plural_suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        grammar.add_inflection_rule(grammar.default_inflection_class(self.noun), [self.plural], self.plural_suffix)
        self.foot = self.proto.lexicon.add("fot", ["foot"])
        grammar.set_part_of_speech(self.foot, self.noun)
        self.sees = self.proto.lexicon.add("mira", ["see"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        # foti > foci > føci > føti > føt, and mira > mir.
        for notation in ("t > c / _i", "o > ø / _c", "c > t", "i > ∅ / _#", "a > ∅ / _#"):
            self.descents.add_sound_change(self.link, notation)
        self.story = self.proto.texts.add("Story")
        self.sentence = self.story.add_sentence(
            [WordToken(self.foot.id, (self.plural.id,)), WordToken(self.sees.id), UnknownWordToken("zug"), PunctuationToken(".")], "The feet see a zug.")
        self.proto.texts.set_carried(self.story)

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def copy(self, language=None):
        language = language if language is not None else self.daughter
        copy = language.texts.copy_of(self.story.id)
        self.assertIsNotNone(copy)
        assert copy is not None
        return copy

    def inherited(self, entry):
        return inherited_entries(self.descents, self.link)[entry.id]

class TestCarrying(CarriedTextsCase):
    def test_a_text_is_not_carried_until_marked(self):
        self.proto.texts.set_carried(self.story, False)
        self.assertFalse(self.story.carried)
        self.project.recalculate(self.daughter)
        self.assertEqual(list(self.daughter.texts), [])

    def test_recalculating_carries_the_text_through_the_sound_changes(self):
        report = self.project.recalculate(self.daughter)
        copy = self.copy()
        self.assertEqual(report.texts, (copy,))
        self.assertEqual(copy.name, "Story")
        self.assertEqual(copy.carried_from, self.story.id)
        # The copy carries on down the family, until it's unmarked in the daughter.
        self.assertTrue(copy.carried)
        [sentence] = copy.sentences
        self.assertEqual(sentence.carried_from, self.sentence.id)
        self.assertFalse(sentence.is_hand_edited)
        self.assertEqual(sentence.translation, "The feet see a zug.")
        foot, sees = self.inherited(self.foot), self.inherited(self.sees)
        daughter_plural = self.daughter.grammar.find_category("Number").values[1]
        self.assertEqual(sentence.tokens, (WordToken(foot.id, (daughter_plural.id,)), WordToken(sees.id), UnknownWordToken("zug"), PunctuationToken(".")))
        # The plural is the Irregular Form Recalculation made from the evolved parent cell.
        self.assertEqual(self.daughter.texts.spell(sentence).text(), "føt mir zug.")
        self.assertEqual(self.proto.texts.spell(self.sentence).text(), "foti mira zug.")

    def test_the_carried_text_spells_in_the_daughters_orthography(self):
        self.project.recalculate(self.daughter)
        latin = self.project.scripts.add_from_preset("Latin")
        orthography = self.daughter.orthographies.add("Romanization", latin)
        for phonemes, text in (("f", "f"), ("ø", "oe"), ("t", "t"), ("m", "m"), ("i", "i"), ("r", "r")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        self.assertEqual(self.daughter.texts.spell(self.copy().sentences[0], orthography).text(), "foet mir zug.")
        # Orthographies aren't carried.
        self.assertEqual(len(self.proto.orthographies), 0)

    def test_recalculating_again_keeps_the_ids_and_changes_nothing(self):
        self.project.recalculate(self.daughter)
        copy = self.copy()
        ids = (copy.id, [s.id for s in copy.sentences], [s.tokens for s in copy.sentences])
        report = self.project.recalculate(self.daughter)
        self.assertTrue(report.is_empty)
        self.assertEqual(report.texts, ())
        self.assertIs(self.copy(), copy)
        self.assertEqual((copy.id, [s.id for s in copy.sentences], [s.tokens for s in copy.sentences]), ids)
        self.assertEqual(len(self.daughter.texts), 1)

    def test_later_recalculations_follow_the_parent(self):
        self.project.recalculate(self.daughter)
        copy = self.copy()
        old_id = copy.sentences[0].id
        self.story.set_translation(self.sentence, "The feet see.")
        self.story.set_tokens(self.sentence, [WordToken(self.foot.id, (self.singular.id,)), WordToken(self.sees.id), PunctuationToken("!")])
        second = self.story.add_sentence([WordToken(self.sees.id)], "See.")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.texts, (copy,))
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        first, carried = copy.sentences
        self.assertEqual(first.id, old_id)
        self.assertEqual(first.translation, "The feet see.")
        self.assertEqual(self.daughter.texts.spell(first).text(), "fot mir!")
        self.assertEqual(carried.carried_from, second.id)
        # A Sentence the parent removed goes from the copy.
        self.story.remove_sentence(self.sentence)
        self.project.recalculate(self.daughter)
        self.assertEqual([s.id for s in copy.sentences], [carried.id])

    def test_sound_changes_change_the_carried_text(self):
        self.project.recalculate(self.daughter)
        self.descents.add_sound_change(self.link, "f > p")
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.texts.spell(self.copy().sentences[0]).text(), "pøt mir zug.")

    def test_a_name_the_daughter_already_has(self):
        self.daughter.texts.add("Story")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.copy().name, "Story (Proto-Test)")
        # After that, the name is the daughter's own.
        self.daughter.texts.rename(self.copy(), "The Feet")
        self.proto.texts.rename(self.story, "Old Story")
        self.project.recalculate(self.daughter)
        self.assertEqual(self.copy().name, "The Feet")

    def test_the_story_goes_down_the_family(self):
        self.project.recalculate(self.daughter)
        granddaughter = self.project.add_daughter(self.daughter, "Late Test")
        self.descents.add_sound_change(self.descents.links_into(granddaughter)[0], "ø > e")
        self.project.recalculate(granddaughter)
        copy = granddaughter.texts.copy_of(self.copy().id)
        assert copy is not None
        self.assertEqual(granddaughter.texts.spell(copy.sentences[0]).text(), "fet mir zug.")
        # Unmarking it in the middle stops it there, and the granddaughter's copy becomes its own.
        self.daughter.texts.set_carried(self.copy(), False)
        self.assertTrue(self.descents.is_out_of_date(granddaughter))
        report = self.project.recalculate(granddaughter)
        self.assertEqual(report.texts, (copy,))
        self.assertIsNone(copy.carried_from)
        self.assertIsNone(copy.sentences[0].carried_from)
        self.assertEqual(granddaughter.texts.spell(copy.sentences[0]).text(), "fet mir zug.")

    def test_two_parents_each_carry_their_own(self):
        other = self.project.add_language("Other")
        word = other.lexicon.add("ka", ["dog"])
        other_text = other.texts.add("Story")
        other_text.add_sentence([WordToken(word.id)], "Dog.")
        other.texts.set_carried(other_text)
        self.descents.link(other, self.daughter)
        self.project.recalculate(self.daughter)
        self.assertEqual([t.name for t in self.daughter.texts], ["Story", "Story (Other)"])
        copy = self.daughter.texts.copy_of(other_text.id)
        assert copy is not None
        self.assertEqual(self.daughter.texts.spell(copy.sentences[0]).text(), "ka")

    def test_no_carried_text_adds_nothing_to_the_fingerprint(self):
        # So daughters Recalculated before carried Texts don't show out of date.
        self.proto.texts.set_carried(self.story, False)
        self.assertEqual(list(text_inputs(self.descents, self.link)), [])
        self.proto.texts.set_carried(self.story)
        self.assertEqual(list(text_inputs(self.descents, self.link))[0], ("carried text", self.story.id))

class TestHandEdits(CarriedTextsCase):
    def setUp(self):
        super().setUp()
        self.project.recalculate(self.daughter)
        self.carried = self.copy().sentences[0]

    def test_a_hand_edited_sentence_is_kept(self):
        copy = self.copy()
        sees = self.inherited(self.sees)
        copy.set_tokens(self.carried, [WordToken(sees.id), PunctuationToken("?")])
        copy.set_translation(self.carried, "Seeing?")
        self.assertTrue(self.carried.is_hand_edited)
        # Like an Exception, the hand edit shows the daughter out of date, and Recalculating changes nothing.
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.story.set_translation(self.sentence, "Feet see.")
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.texts, ())
        self.assertEqual(self.carried.tokens, (WordToken(sees.id), PunctuationToken("?")))
        self.assertEqual(self.carried.translation, "Seeing?")
        # Rebuilding it puts the parent's back.
        copy.rebuild_sentence(self.carried)
        self.assertFalse(self.carried.is_hand_edited)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.carried.translation, "Feet see.")
        self.assertEqual(self.daughter.texts.spell(self.carried).text(), "føt mir zug.")

    def test_setting_the_same_words_is_not_an_edit(self):
        copy = self.copy()
        copy.set_tokens(self.carried, self.carried.tokens)
        copy.set_translation(self.carried, self.carried.translation)
        self.assertFalse(self.carried.is_hand_edited)

    def test_coining_a_carried_unknown_word_is_an_edit(self):
        entry = self.daughter.texts.coin("zug", "zug", ["zug"])
        self.assertEqual(self.carried.tokens[2], WordToken(entry.id))
        self.assertTrue(self.carried.is_hand_edited)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.carried.tokens[2], WordToken(entry.id))

    def test_a_hand_edit_goes_with_its_parent_sentence(self):
        self.copy().set_translation(self.carried, "Mine.")
        self.story.remove_sentence(self.sentence)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.copy().sentences, [])

    def test_own_sentences_stay_where_they_were(self):
        copy = self.copy()
        sees = self.inherited(self.sees)
        before = copy.add_sentence([WordToken(sees.id)], "Before.", index=0)
        after = copy.add_sentence([WordToken(sees.id)], "After.")
        self.assertIsNone(after.carried_from)
        second = self.story.add_sentence([WordToken(self.sees.id)], "Second.")
        self.project.recalculate(self.daughter)
        self.assertEqual([s.translation for s in copy.sentences], ["Before.", self.carried.translation, "After.", "Second."])
        self.assertEqual(copy.sentences[3].carried_from, second.id)
        # A carried Sentence removed by hand comes back in the parent's order, after the copy's own Sentences that were before it.
        copy.remove_sentence(self.carried)
        self.project.recalculate(self.daughter)
        self.assertEqual([s.translation for s in copy.sentences], ["Before.", "After.", "The feet see a zug.", "Second."])
        # One moved by hand goes back too, and the copy's own Sentences go after the carried one they were after.
        copy.move_sentence(copy.sentences[3], 0)
        self.project.recalculate(self.daughter)
        self.assertEqual([s.translation for s in copy.sentences], ["The feet see a zug.", "Second.", "Before.", "After."])

    def test_removing_the_copy_brings_it_back(self):
        self.daughter.texts.remove(self.copy())
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertEqual(self.copy().sentences[0].translation, "The feet see a zug.")

    def test_a_removed_parent_text_leaves_the_copy_as_the_daughters_own(self):
        copy = self.copy()
        self.proto.texts.remove(self.story)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.texts, (copy,))
        self.assertIsNone(copy.carried_from)
        self.assertEqual(len(copy), 1)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))

    def test_unmarking_leaves_the_copy_as_the_daughters_own(self):
        copy = self.copy()
        self.proto.texts.set_carried(self.story, False)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertIsNone(copy.carried_from)
        self.assertEqual(self.daughter.texts.spell(copy.sentences[0]).text(), "føt mir zug.")
        # Marking it again makes a new copy.
        self.proto.texts.set_carried(self.story)
        self.project.recalculate(self.daughter)
        self.assertEqual([t.name for t in self.daughter.texts], ["Story", "Story (Proto-Test)"])

    def test_detaching_leaves_the_copy_as_the_daughters_own(self):
        copy = self.copy()
        self.descents.detach(self.link)
        self.assertIsNone(copy.carried_from)
        self.assertEqual(self.daughter.texts.spell(copy.sentences[0]).text(), "føt mir zug.")

    def test_removing_the_parent_leaves_the_copy_as_the_daughters_own(self):
        copy = self.copy()
        self.project.remove_language(self.proto)
        self.assertIsNone(copy.carried_from)
        self.assertEqual(len(copy), 1)

class TestTokens(CarriedTextsCase):
    def test_a_word_with_no_inherited_entry_is_flagged_with_its_evolved_form(self):
        # Before any Recalculation, the daughter has nothing inherited, so each word is unknown, spelled as it evolves.
        tokens = tuple(carry_token(self.descents, self.link, token, {}) for token in self.sentence.tokens)
        self.assertEqual(tokens, (UnknownWordToken("føt"), UnknownWordToken("mir"), UnknownWordToken("zug"), PunctuationToken(".")))

    def test_a_word_whose_entry_is_gone_from_the_daughter_is_flagged_in_the_copy(self):
        self.project.recalculate(self.daughter)
        foot = self.inherited(self.foot)
        # Removing the inherited Entry by hand turns the word unknown, and Recalculation inherits it again and points the word back at it.
        self.daughter.lexicon.remove(foot)
        sentence = self.copy().sentences[0]
        self.assertIsInstance(sentence.tokens[0], UnknownWordToken)
        self.project.recalculate(self.daughter)
        self.assertEqual(sentence.tokens[0], WordToken(self.inherited(self.foot).id, sentence.tokens[0].value_ids))  # pyright: ignore[reportAttributeAccessIssue]

    def test_values_are_matched_by_name(self):
        daughter_grammar = self.daughter.grammar
        number = daughter_grammar.find_category("Number")
        assert number is not None
        self.assertEqual(carry_values(self.proto.grammar, daughter_grammar, [self.plural.id]), (number.values[1].id,))
        # A Value the daughter lost falls away, so the word takes the cell without it. It's kept as a Grammar Exception (#115),
        # since a plain edit to the daughter's Inherited Grammar would come back on the next Recalculation.
        self.keep_grammar_edit(lambda: daughter_grammar.remove_value(number.values[1]))
        self.assertEqual(carry_values(self.proto.grammar, daughter_grammar, [self.plural.id]), ())
        self.project.recalculate(self.daughter)
        self.assertEqual(self.copy().sentences[0].tokens[0], WordToken(self.inherited(self.foot).id, ()))

    def test_values_follow_their_origin_across_a_rename(self):
        # With #115, the daughter's plural comes from the parent's, so renaming it in the daughter keeps the word plural.
        self.project.recalculate(self.daughter)
        number = self.daughter.grammar.find_category("Number")
        assert number is not None
        plural = number.values[1]
        self.keep_grammar_edit(lambda: self.daughter.grammar.rename_value(plural, "many"))
        self.project.recalculate(self.daughter)
        self.assertEqual(plural.name, "many")
        self.assertEqual(self.copy().sentences[0].tokens[0], WordToken(self.inherited(self.foot).id, (plural.id,)))
        self.assertEqual(carry_values(self.proto.grammar, self.daughter.grammar, [self.plural.id]), ())
        self.assertEqual(carry_values(self.proto.grammar, self.daughter.grammar, [self.plural.id], value_origins(self.descents, self.link)),
                         (plural.id,))

    def keep_grammar_edit(self, edit):
        # Edit the daughter's Grammar the way the Grammar page does, so the edit is kept as a Grammar Exception.
        before = GrammarContent.of(self.daughter.grammar)
        edit()
        self.descents.keep_grammar_edits(self.daughter, before)

    def test_a_values_that_pick_no_cell_are_flagged(self):
        # The daughter's Noun loses Number, so the plural picks no cell, and the word is flagged as not fitting its Paradigm.
        self.project.recalculate(self.daughter)
        daughter_grammar = self.daughter.grammar
        number = daughter_grammar.find_category("Number")
        assert number is not None
        noun = daughter_grammar.find_part_of_speech("Noun")
        assert noun is not None
        def edit():
            verb = daughter_grammar.add_part_of_speech("Verb")
            daughter_grammar.link_category(number, verb)
            daughter_grammar.unlink_category(number, noun)
        self.keep_grammar_edit(edit)
        self.project.recalculate(self.daughter)
        [resolved, *_] = self.daughter.texts.resolve(self.copy().sentences[0])
        self.assertFalse(resolved.fits_paradigm)

class TestSaving(CarriedTextsCase):
    def test_round_trip(self):
        self.project.recalculate(self.daughter)
        copy = self.copy()
        own = copy.add_sentence([PunctuationToken("!")], "Mine.")
        copy.set_translation(copy.sentences[0], "Edited.")
        self.project.recalculate(self.daughter)
        loaded = self.round_trip()
        proto, daughter = loaded.languages
        story = proto.texts.get(self.story.id)
        assert story is not None
        self.assertTrue(story.carried)
        self.assertIsNone(story.carried_from)
        loaded_copy = daughter.texts.get(copy.id)
        assert loaded_copy is not None
        self.assertFalse(loaded.is_dirty)
        self.assertEqual(loaded_copy.carried_from, self.story.id)
        self.assertTrue(loaded_copy.carried)
        self.assertEqual([(s.id, s.tokens, s.translation, s.carried_from, s.is_hand_edited) for s in loaded_copy.sentences],
                         [(s.id, s.tokens, s.translation, s.carried_from, s.is_hand_edited) for s in copy.sentences])
        self.assertIsNone(loaded_copy.get_sentence(own.id).carried_from)  # pyright: ignore[reportOptionalMemberAccess]
        self.assertEqual(daughter.texts.spell(loaded_copy.sentences[0]).text(), "føt mir zug.")
        # It's still up to date, and Recalculating keeps the hand edit.
        self.assertFalse(loaded.descents.is_out_of_date(daughter))
        loaded.recalculate(daughter)
        self.assertEqual(loaded_copy.sentences[0].translation, "Edited.")

    def test_a_copy_of_a_removed_text_loads_and_is_released_later(self):
        self.project.recalculate(self.daughter)
        self.proto.texts.remove(self.story)
        loaded = self.round_trip()
        daughter = loaded.languages[1]
        [copy] = daughter.texts
        self.assertEqual(copy.carried_from, self.story.id)
        self.assertTrue(loaded.descents.is_out_of_date(daughter))
        loaded.recalculate(daughter)
        self.assertIsNone(copy.carried_from)

    def corrupt(self, change) -> str:
        self.project.recalculate(self.daughter)
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError) as caught:
            Project.load(self.file)
        return str(caught.exception)

    def test_a_carried_sentence_in_a_text_of_its_own_is_corrupt(self):
        def change(contents):
            for record in contents.records(ChunkType.TEXTS):
                record.carried_from = 0
        self.assertIn("isn't", self.corrupt(change))

    def test_two_copies_of_one_sentence_are_corrupt(self):
        def change(contents):
            records = [r for r in contents.records(ChunkType.SENTENCES) if r.carried_from]
            copy = type(records[0])()
            copy.CopyFrom(records[0])
            copy.id = 999999
            copy.position = 1
            contents.add_record(ChunkType.SENTENCES, copy)
        self.assertIn("second copy", self.corrupt(change))

if __name__ == '__main__':
    unittest.main()
