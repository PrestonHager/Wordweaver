# test/test_word_order_shift.py
# Word Order Shifts, with carried Texts reordered (#124).

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from grammar import WordOrder
from grammar_exception import GrammarContent
from language_change import ChangeKind, Scope
from sound_change_catalog import FILLED_IN, catalog
from texts import PunctuationToken, UnknownWordToken, WordToken
from word_order_shift import WordOrderShift, add_word_order_shift, reorder, set_word_order_shift, word_order_before
from wordweaver_project import LanguageKind, Project
from wwformat import ChunkType, CorruptFileError, FileContents

def words(*names: str):
    # Plain tokens for reorder: a word's text says its role, like "V" for a verb or "N" for a noun.
    return tuple(PunctuationToken(name) if name in ".?!,¿" else UnknownWordToken(name) for name in names)

def text(tokens) -> list[str]:
    return [token.text for token in tokens]

def is_verb(token) -> bool:
    return getattr(token, "text", "").startswith("V")

def is_noun(token) -> bool:
    return getattr(token, "text", "").startswith("N")

class TestReorder(unittest.TestCase):
    def order(self, tokens, old: WordOrder, new: WordOrder):
        result = reorder(tokens, old, new, is_verb, is_noun)
        return None if result is None else text(result)

    def test_sov_to_svo(self):
        self.assertEqual(self.order(words("Ndog", "Nbread", "Veats", "."), WordOrder.SOV, WordOrder.SVO), ["Ndog", "Veats", "Nbread", "."])

    def test_every_order_round_trips(self):
        # Going from one order to another and back gives the Sentence back.
        orders = [o for o in WordOrder if o is not WordOrder.FREE]
        start = words("Ndog", "Nbread", "Veats", "!")
        for old in orders:
            for new in orders:
                with self.subTest(old=old.name, new=new.name):
                    there = reorder(reorder(start, WordOrder.SOV, old, is_verb, is_noun) or (), old, new, is_verb, is_noun)
                    assert there is not None
                    roles = {"Ndog": "S", "Nbread": "O", "Veats": "V"}
                    self.assertEqual("".join(roles[w] for w in text(there)[:-1]), new.name)
                    self.assertEqual(text(reorder(there, new, WordOrder.SOV, is_verb, is_noun) or ()), text(start))

    def test_punctuation_stays_at_the_edges(self):
        self.assertEqual(self.order(words("¿", "Ndog", "Nbread", "Veats", "?"), WordOrder.SOV, WordOrder.VSO), ["¿", "Veats", "Ndog", "Nbread", "?"])

    def test_words_go_with_their_noun(self):
        # Words before their nouns: "the big dog the bread eats".
        self.assertEqual(self.order(words("the", "big", "Ndog", "the", "Nbread", "Veats"), WordOrder.SOV, WordOrder.SVO),
                         ["the", "big", "Ndog", "Veats", "the", "Nbread"])
        # Words after their nouns: "dog big bread the eats".
        self.assertEqual(self.order(words("Ndog", "big", "Nbread", "the", "Veats"), WordOrder.SOV, WordOrder.SVO),
                         ["Ndog", "big", "Veats", "Nbread", "the"])
        # Opposite sides of the verb need no nouns at all.
        self.assertEqual(self.order(words("the", "dog", "Veats", "some", "bread"), WordOrder.SVO, WordOrder.VOS),
                         ["Veats", "some", "bread", "the", "dog"])

    def test_a_verb_of_more_than_one_word_stays_together(self):
        self.assertEqual(self.order(words("Ndog", "Nbread", "Vwill", "Veat"), WordOrder.SOV, WordOrder.SVO), ["Ndog", "Vwill", "Veat", "Nbread"])

    def test_one_argument_is_the_subject(self):
        self.assertEqual(self.order(words("the", "Ndog", "Vsleeps", "."), WordOrder.SOV, WordOrder.VSO), ["Vsleeps", "the", "Ndog", "."])
        self.assertEqual(self.order(words("Ndog", "Vsleeps"), WordOrder.SVO, WordOrder.OVS), ["Vsleeps", "Ndog"])

    def test_what_cant_be_told_gives_none(self):
        cases = {
            "no verb": words("Ndog", "Nbread"),
            "two verbs apart": words("Vgo", "Ndog", "Veat"),
            "a comma": words("Ndog", ",", "Nbread", "Veats"),
            "three nouns": words("Ndog", "Nbread", "Ncat", "Veats"),
            "no nouns on a side of two": words("a", "b", "Veats"),
            "can't tell where to cut": words("Ndog", "the", "Nbread", "Veats"),
            "words where there should be none": words("Ndog", "Nbread", "Veats", "Nmore"),
        }
        for name, tokens in cases.items():
            with self.subTest(name):
                self.assertIsNone(reorder(tokens, WordOrder.SOV, WordOrder.SVO, is_verb, is_noun))

    def test_free_word_order(self):
        tokens = words("Ndog", "Nbread", "Veats")
        self.assertEqual(self.order(tokens, WordOrder.SOV, WordOrder.FREE), text(tokens))
        self.assertIsNone(reorder(tokens, WordOrder.FREE, WordOrder.SVO, is_verb, is_noun))

class WordOrderCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Family")
        self.proto = self.project.add_language("Proto-Test", LanguageKind.PROTO_LANGUAGE)
        self.proto.inventory.set_symbols(["k", "t", "o", "a", "i", "m", "r", "n"])
        grammar = self.proto.grammar
        grammar.word_order = WordOrder.SOV
        self.noun = grammar.add_part_of_speech("Noun")
        self.verb = grammar.add_part_of_speech("Verb")
        self.dog = self.add("kato", ["dog"], self.noun)
        self.bread = self.add("mari", ["bread"], self.noun)
        self.eats = self.add("noma", ["eat"], self.verb)
        self.the = self.proto.lexicon.add("ta", ["the"])
        self.daughter = self.project.add_daughter(self.proto, "Test")
        self.descents = self.project.descents
        self.link = self.descents.links_into(self.daughter)[0]
        self.descents.add_sound_change(self.link, "a > ∅ / _#")
        self.story = self.proto.texts.add("Story")
        # "The dog the bread eats." in SOV.
        self.sentence = self.story.add_sentence([WordToken(self.the.id), WordToken(self.dog.id), WordToken(self.the.id), WordToken(self.bread.id),
                                                 WordToken(self.eats.id), PunctuationToken(".")], "The dog eats the bread.")
        self.proto.texts.set_carried(self.story)

    def tearDown(self):
        self.temp_dir.cleanup()

    def add(self, form: str, glosses: list[str], part_of_speech):
        entry = self.proto.lexicon.add(form, glosses)
        self.proto.grammar.set_part_of_speech(entry, part_of_speech)
        return entry

    def shift(self, old=WordOrder.SOV, new=WordOrder.SVO, **kwargs) -> WordOrderShift:
        return add_word_order_shift(self.descents, self.link, old, new, **kwargs)

    def copy(self, language=None):
        language = language if language is not None else self.daughter
        copy = language.texts.copy_of(self.story.id)
        assert copy is not None
        return copy

    def read(self, sentence, language=None) -> str:
        language = language if language is not None else self.daughter
        return language.texts.spell(sentence).text()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

class TestWordOrderShift(WordOrderCase):
    def test_a_shift_has_its_orders_and_finds_verbs_and_nouns_by_name(self):
        change = self.shift(name="Verb fronting", description="the verb moves up")
        self.assertIs(change.kind, ChangeKind.WORD_ORDER_SHIFT)
        self.assertEqual((change.old_order, change.new_order), (WordOrder.SOV, WordOrder.SVO))
        self.assertEqual(change.notation, "SOV > SVO")
        self.assertEqual(change.verbs, {self.verb})
        self.assertEqual(change.nouns, {self.noun})
        self.assertEqual(self.descents.changes(self.link)[-1], change)

    def test_bad_shifts_are_refused(self):
        with self.assertRaises(ValueError):
            self.shift(WordOrder.SOV, WordOrder.SOV)
        other = self.project.add_language("Other")
        stranger = other.grammar.add_part_of_speech("Verb")
        with self.assertRaises(ValueError):
            self.shift(verbs=[stranger])
        change = self.shift()
        with self.assertRaises(ValueError):
            set_word_order_shift(self.descents, change, new_order=WordOrder.SOV)
        self.assertEqual(change.new_order, WordOrder.SVO)

    def test_it_has_no_scope(self):
        change = self.shift()
        self.assertFalse(change.has_scope)
        with self.assertRaises(ValueError):
            self.descents.set_scope(change, Scope.sporadic([self.dog]))
        # A plain Regular Scope is what it has anyway.
        self.descents.set_scope(change, Scope())

    def test_recalculating_shifts_the_daughters_word_order(self):
        self.shift()
        report = self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.grammar.word_order, WordOrder.SVO)
        self.assertTrue(report.grammar_settings_changed)

    def test_a_shift_from_another_order_does_nothing(self):
        self.shift(WordOrder.VSO, WordOrder.SVO)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.grammar.word_order, WordOrder.SOV)
        self.assertEqual(self.read(self.copy().sentences[0]), "t kato t mari nom.")

    def test_shifts_run_in_order(self):
        first = self.shift(WordOrder.SOV, WordOrder.SVO)
        self.shift(WordOrder.SVO, WordOrder.VSO)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.grammar.word_order, WordOrder.VSO)
        self.assertEqual(self.read(self.copy().sentences[0]), "nom t kato t mari.")
        # Turned off, the first one doesn't run, so neither does the second, which starts from SVO.
        first.enabled = False
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.grammar.word_order, WordOrder.SOV)
        self.assertEqual(self.read(self.copy().sentences[0]), "t kato t mari nom.")

    def test_a_stage_before_the_shift_shows_the_old_word_order(self):
        self.shift()
        before = self.descents.add_stage(self.link, "Middle", 1)
        after = self.descents.add_stage(self.link, "Late", 2)
        self.assertEqual(self.descents.stage_grammar(before).word_order, WordOrder.SOV)
        self.assertEqual(self.descents.stage_grammar(after).word_order, WordOrder.SVO)
        self.assertEqual(word_order_before(self.descents, self.link, 1), WordOrder.SOV)
        self.assertEqual(word_order_before(self.descents, self.link), WordOrder.SVO)

    def test_adding_or_changing_a_shift_shows_the_daughter_out_of_date(self):
        self.project.recalculate(self.daughter)
        change = self.shift()
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        set_word_order_shift(self.descents, change, new_order=WordOrder.VSO)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        self.project.recalculate(self.daughter)
        set_word_order_shift(self.descents, change, verbs=[])
        self.assertTrue(self.descents.is_out_of_date(self.daughter))

    def test_a_hand_edited_word_order_is_kept(self):
        self.shift()
        self.project.recalculate(self.daughter)
        before = GrammarContent.of(self.daughter.grammar)
        self.daughter.grammar.word_order = WordOrder.OSV
        self.descents.keep_grammar_edits(self.daughter, before)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.grammar.word_order, WordOrder.OSV)

class TestCarriedTexts(WordOrderCase):
    def test_a_shift_changes_a_carried_texts_order(self):
        self.project.recalculate(self.daughter)
        self.assertEqual(self.read(self.copy().sentences[0]), "t kato t mari nom.")
        self.shift()
        report = self.project.recalculate(self.daughter)
        copy = self.copy()
        self.assertEqual(self.read(copy.sentences[0]), "t kato nom t mari.")
        self.assertEqual(report.texts, (copy,))
        self.assertEqual(report.texts_reordered, (copy,))
        self.assertEqual(report.sentences_unordered, ())
        # The parent's Text keeps its own order, and recalculating again changes nothing.
        self.assertEqual(self.read(self.sentence, self.proto), "ta kato ta mari noma.")
        again = self.project.recalculate(self.daughter)
        self.assertTrue(again.is_empty)
        self.assertEqual(again.texts_reordered, ())

    def test_removing_the_shift_puts_the_old_order_back(self):
        change = self.shift()
        self.project.recalculate(self.daughter)
        self.descents.remove_change(change)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.read(self.copy().sentences[0]), "t kato t mari nom.")

    def test_a_hand_edited_sentence_is_left_alone(self):
        self.project.recalculate(self.daughter)
        copy = self.copy()
        sentence = copy.sentences[0]
        copy.set_translation(sentence, "Edited.")
        edited = sentence.tokens
        self.shift()
        report = self.project.recalculate(self.daughter)
        self.assertEqual(sentence.tokens, edited)
        self.assertEqual(report.sentences_unordered, ())

    def test_sentences_it_cant_reorder_are_left_and_counted(self):
        verbless = self.story.add_sentence([WordToken(self.the.id), WordToken(self.dog.id), PunctuationToken("!")])
        unknown = self.story.add_sentence([UnknownWordToken("zug"), WordToken(self.dog.id), WordToken(self.bread.id)])
        one_word = self.story.add_sentence([WordToken(self.dog.id), PunctuationToken("!")])
        self.shift()
        report = self.project.recalculate(self.daughter)
        copy = self.copy()
        by_parent = {s.carried_from: s for s in copy.sentences}
        self.assertEqual(report.sentences_unordered, (by_parent[verbless.id], by_parent[unknown.id]))
        self.assertEqual(self.read(by_parent[verbless.id]), "t kato!")
        self.assertEqual(self.read(by_parent[one_word.id]), "kato!")
        self.assertEqual(self.read(by_parent[self.sentence.id]), "t kato nom t mari.")
        # They're listed again each time, since they're still in the old order, even when nothing changed.
        again = self.project.recalculate(self.daughter)
        self.assertTrue(again.is_empty)
        self.assertEqual(len(again.sentences_unordered), 2)

    def test_picked_parts_of_speech_find_the_verb(self):
        # A Language that names its Parts of Speech its own way picks them in the Shift.
        action = self.proto.grammar.add_part_of_speech("Doing word")
        runs = self.add("rani", ["run"], action)
        self.story.add_sentence([WordToken(self.dog.id), WordToken(self.bread.id), WordToken(runs.id)])
        change = self.shift()
        report = self.project.recalculate(self.daughter)
        self.assertEqual(len(report.sentences_unordered), 1)
        set_word_order_shift(self.descents, change, verbs=[self.verb, action])
        report = self.project.recalculate(self.daughter)
        self.assertEqual(report.sentences_unordered, ())
        self.assertEqual(self.read(self.copy().sentences[1]), "kato rani mari")

    def test_the_story_goes_on_down_the_family(self):
        self.shift()
        grand = self.project.add_daughter(self.daughter, "Late Test")
        link = self.descents.links_into(grand)[0]
        add_word_order_shift(self.descents, link, WordOrder.SVO, WordOrder.VOS)
        self.project.recalculate(self.daughter)
        self.project.recalculate(grand)
        self.assertEqual(grand.grammar.word_order, WordOrder.VOS)
        copy = grand.texts.copy_of(self.copy().id)
        assert copy is not None
        self.assertEqual(self.read(copy.sentences[0], grand), "nom t mari t kato.")

    def test_a_second_parent_link_follows_its_own_shift(self):
        # A daughter's Grammar comes down its first link, but each link's Texts follow that link's Changes.
        other = self.project.add_language("Other", LanguageKind.PROTO_LANGUAGE)
        other.inventory.set_symbols(["k", "a"])
        other.grammar.word_order = WordOrder.SVO
        verb = other.grammar.add_part_of_speech("verb")
        noun = other.grammar.add_part_of_speech("n.")
        cat = other.lexicon.add("ka", ["cat"])
        go = other.lexicon.add("ak", ["go"])
        other.grammar.set_part_of_speech(cat, noun)
        other.grammar.set_part_of_speech(go, verb)
        tale = other.texts.add("Tale")
        tale.add_sentence([WordToken(cat.id), WordToken(go.id), WordToken(cat.id)])
        other.texts.set_carried(tale)
        link = self.descents.link(other, self.daughter)
        add_word_order_shift(self.descents, link, WordOrder.SVO, WordOrder.OSV)
        self.project.recalculate(self.daughter)
        self.assertEqual(self.daughter.grammar.word_order, WordOrder.SOV)
        copy = self.daughter.texts.copy_of(tale.id)
        assert copy is not None
        self.assertEqual(len(copy.sentences), 1)
        # The parent's Word Order counts on that link too.
        self.assertFalse(self.descents.is_out_of_date(self.daughter))
        other.grammar.word_order = WordOrder.VSO
        self.assertTrue(self.descents.is_out_of_date(self.daughter))

    def test_a_sentence_whose_verb_loses_its_part_of_speech_is_left(self):
        self.shift()
        self.project.recalculate(self.daughter)
        self.proto.grammar.set_part_of_speech(self.eats, None)
        self.assertTrue(self.descents.is_out_of_date(self.daughter))
        report = self.project.recalculate(self.daughter)
        self.assertEqual(len(report.sentences_unordered), 1)
        self.assertEqual(self.read(self.copy().sentences[0]), "t kato t mari nom.")

class TestSaving(WordOrderCase):
    def test_round_trip(self):
        change = self.shift(WordOrder.SOV, WordOrder.VSO, name="Verb fronting", description="the verb goes first")
        change.enabled = False
        self.project.recalculate(self.daughter)
        loaded = self.round_trip()
        proto, daughter = loaded.languages
        link = loaded.descents.links_into(daughter)[0]
        loaded_change = loaded.descents.changes(link)[-1]
        assert isinstance(loaded_change, WordOrderShift)
        self.assertEqual((loaded_change.id, loaded_change.old_order, loaded_change.new_order, loaded_change.name, loaded_change.description,
                          loaded_change.enabled), (change.id, WordOrder.SOV, WordOrder.VSO, "Verb fronting", "the verb goes first", False))
        self.assertEqual({p.id for p in loaded_change.verbs}, {self.verb.id})
        self.assertEqual({p.id for p in loaded_change.nouns}, {self.noun.id})
        self.assertIs(next(iter(loaded_change.verbs)), proto.grammar.get_part_of_speech(self.verb.id))
        self.assertFalse(loaded.descents.is_out_of_date(daughter))

    def test_a_removed_part_of_speech_is_not_saved(self):
        self.shift()
        self.proto.grammar.remove_part_of_speech(self.verb)
        loaded = self.round_trip()
        change = loaded.descents.changes(loaded.descents.links_into(loaded.languages[1])[0])[-1]
        assert isinstance(change, WordOrderShift)
        self.assertEqual(change.verbs, frozenset())

    def corrupt(self, edit) -> None:
        self.shift()
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        record = next(r for r in contents.records(ChunkType.LANGUAGE_CHANGES) if r.kind == ChangeKind.WORD_ORDER_SHIFT)
        edit(record)
        contents.write(self.file)

    def test_a_shift_to_the_same_order_is_corrupt(self):
        self.corrupt(lambda record: setattr(record, "new_word_order", record.old_word_order))
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_a_part_of_speech_not_in_the_parent_is_corrupt(self):
        self.corrupt(lambda record: record.verb_part_of_speech_ids.append(9999))
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_a_word_order_from_a_newer_version_drops_the_shift(self):
        self.corrupt(lambda record: setattr(record, "new_word_order", 40))
        loaded = Project.load(self.file)
        link = loaded.descents.links_into(loaded.languages[1])[0]
        self.assertFalse(any(isinstance(c, WordOrderShift) for c in loaded.descents.changes(link)))

class TestCatalog(WordOrderCase):
    def test_the_catalog_has_a_word_order_shift(self):
        [entry] = catalog(ChangeKind.WORD_ORDER_SHIFT)
        self.assertEqual(entry.title, "Word Order Shift: the usual order of subject, verb, and object changes")
        self.assertEqual(entry.template, "SOV > SVO")
        # Its Word Orders and Parts of Speech are picked in its own dialog, so it can't be added as it is.
        self.assertIn(ChangeKind.WORD_ORDER_SHIFT, FILLED_IN)
        with self.assertRaises(ValueError):
            entry.add_to(self.descents, self.link)
        self.assertEqual(self.descents.changes(self.link)[1:], [])

if __name__ == '__main__':
    unittest.main()
