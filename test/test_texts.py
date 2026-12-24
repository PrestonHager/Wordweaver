# test/test_texts.py

import tempfile
import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from lexicon import AffixType, Form, InfixEdge, MorphemeRole
from texts import NO_FORM, PunctuationToken, UnknownWordToken, WordToken, join_tokens
from wordweaver_project import Project
from wwformat import ChunkType, CorruptFileError, FileContents, pb

def snapshot(project: Project) -> list:
    # Everything about the Texts that should survive a save, in order.
    return [(language.id, [(t.id, t.name, [(s.id, s.tokens, s.translation) for s in t.sentences]) for t in language.texts])
            for language in project.languages]

class TestTexts(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file = path.join(self.temp_dir.name, "test.wwproj")
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        self.grammar = self.language.grammar
        self.texts = self.language.texts
        # Nouns mark number with the suffix -i.
        self.noun = self.grammar.add_part_of_speech("noun")
        self.number = self.grammar.add_category("number", [self.noun])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.plural_suffix = self.lexicon.add("i", ["PL"])
        self.lexicon.set_morpheme_role(self.plural_suffix, MorphemeRole.AFFIX, AffixType.SUFFIX)
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.noun), [self.plural], self.plural_suffix)
        self.cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        self.grammar.set_part_of_speech(self.cat, self.noun)
        self.sees = self.lexicon.add("mira", ["see"])

    def tearDown(self):
        self.temp_dir.cleanup()

    def round_trip(self) -> Project:
        self.project.save(self.file)
        return Project.load(self.file)

    def alphabet(self):
        latin = self.project.scripts.add_from_preset("Latin")
        orthography = self.language.orthographies.add("Romanization", latin)
        for phonemes, text in (("ʃ", "sh"), ("a", "a"), ("t", "t"), ("m", "m"), ("i", "i"), ("r", "r")):
            orthography.add_rule(phonemes, orthography.parse_graphemes(text))
        return orthography

    def cats_see(self, text=None):
        # "Cats see." as a plural noun, a verb, and a full stop.
        text = text if text is not None else self.texts.add("Story")
        return text.add_sentence([WordToken(self.cat.id, (self.plural.id,)), WordToken(self.sees.id), PunctuationToken(".")], "The cats see.")

    def test_add_rename_move_and_remove_texts(self):
        story = self.texts.add(" Story ")
        poem = self.texts.add("Poem")
        self.assertEqual([t.name for t in self.texts], ["Story", "Poem"])
        self.texts.rename(poem, "Song")
        self.assertIs(self.texts.find(" song "), poem)
        self.texts.move(poem, 0)
        self.assertEqual(list(self.texts), [poem, story])
        self.texts.remove(poem)
        self.assertEqual(list(self.texts), [story])
        self.assertNotIn(poem, self.texts)
        with self.assertRaises(KeyError):
            self.texts.remove(poem)

    def test_names_must_be_unique_in_a_language_and_not_blank(self):
        story = self.texts.add("Story")
        other = self.texts.add("Other")
        with self.assertRaises(ValueError):
            self.texts.add("  ")
        with self.assertRaises(ValueError):
            self.texts.add("STORY")
        with self.assertRaises(ValueError):
            self.texts.rename(other, "story")
        self.texts.rename(story, "STORY")
        self.project.add_language("Otherish").texts.add("Story")

    def test_add_edit_move_and_remove_sentences(self):
        text = self.texts.add("Story")
        first = self.cats_see(text)
        second = text.add_sentence([WordToken(self.sees.id)], " See. ")
        third = text.add_sentence(index=0)
        self.assertEqual(text.sentences, [third, first, second])
        self.assertEqual(second.translation, "See.")
        self.assertEqual(third.tokens, ())
        text.set_tokens(third, [WordToken(self.cat.id, (self.singular.id,))])
        text.set_translation(third, "A cat.")
        self.assertEqual(third.tokens, (WordToken(self.cat.id, (self.singular.id,)),))
        self.assertEqual(third.translation, "A cat.")
        text.move_sentence(third, 5)
        self.assertEqual(text.sentences, [first, second, third])
        text.remove_sentence(first)
        self.assertEqual(text.sentences, [second, third])
        with self.assertRaises(KeyError):
            text.set_translation(first, "gone")
        with self.assertRaises(KeyError):
            self.texts.add("Other").remove_sentence(second)

    def test_tokens_are_checked(self):
        text = self.texts.add("Story")
        sentence = text.add_sentence()
        bad = [
            [WordToken(9999)],
            # An Affix can't be a word on its own.
            [WordToken(self.plural_suffix.id)],
            # Values have to pick a cell of the Paradigm.
            [WordToken(self.cat.id, (self.singular.id, self.plural.id))],
            [WordToken(self.sees.id, (self.plural.id,))],
            [PunctuationToken(" ")],
            [UnknownWordToken("two words")],
        ]
        for tokens in bad:
            with self.assertRaises(ValueError, msg=tokens):
                text.set_tokens(sentence, tokens)
        self.assertEqual(sentence.tokens, ())
        # A noun has to say which number it's in.
        with self.assertRaises(ValueError):
            text.add_sentence([WordToken(self.cat.id)])
        self.assertEqual(len(text), 1)

    def test_a_word_shows_its_inflected_form(self):
        sentence = self.cats_see()
        resolved = self.texts.resolve(sentence)
        self.assertEqual([str(r.form) if r.form is not None else None for r in resolved], ["ʃati", "mira", None])
        self.assertIs(resolved[0].entry, self.cat)
        self.assertEqual(resolved[0].values, (self.plural,))
        self.assertTrue(resolved[0].fits_paradigm)
        self.assertTrue(resolved[2].is_punctuation)
        self.assertEqual(self.texts.spell(sentence).text(), "ʃati mira.")
        # Editing the Entry reaches the Sentence, since only its ID is stored.
        self.lexicon.edit(self.cat, form=Form(["t", "a", "t"]))
        self.assertEqual(self.texts.spell(sentence).text(), "tati mira.")

    def test_irregular_forms_show_in_sentences(self):
        sentence = self.cats_see()
        self.grammar.set_irregular_form(self.cat, [self.plural], "ʃit")
        self.assertEqual(self.texts.spell(sentence).text(), "ʃit mira.")

    def test_infixed_and_circumfixed_words_resolve_and_spell(self):
        # Verbs mark aspect with the infix -um- after the first consonant, and the circumfix ge-…-t.
        for symbol in ("s", "u", "l", "m", "g", "e", "t", "a"):
            self.language.inventory.add(symbol)
        verb = self.grammar.add_part_of_speech("verb")
        aspect = self.grammar.add_category("aspect", [verb])
        actor = self.grammar.add_value(aspect, "actor", "AV")
        perfect = self.grammar.add_value(aspect, "perfect", "PRF")
        infix = self.lexicon.add("um", ["AV"])
        self.lexicon.set_morpheme_role(infix, MorphemeRole.AFFIX, AffixType.INFIX)
        self.grammar.set_infix_position(infix, InfixEdge.AFTER_FIRST, self.language.get_class("Consonant"))
        circumfix = self.lexicon.add("get", ["PRF"])
        self.lexicon.set_morpheme_role(circumfix, MorphemeRole.AFFIX, AffixType.CIRCUMFIX)
        self.lexicon.set_circumfix_split(circumfix, 2)
        verbs = self.grammar.default_inflection_class(verb)
        self.grammar.add_inflection_rule(verbs, [actor], infix)
        self.grammar.add_inflection_rule(verbs, [perfect], circumfix)
        sulat = self.lexicon.add("sulat", ["write"])
        self.grammar.set_part_of_speech(sulat, verb)
        tokens = self.texts.parse("sumulat gesulatt.")
        self.assertEqual(tokens, (WordToken(sulat.id, (actor.id,)), WordToken(sulat.id, (perfect.id,)), PunctuationToken(".")))
        sentence = self.texts.add("Story").add_sentence(tokens)
        self.assertEqual([r.values for r in self.texts.resolve(sentence)[:2]], [(actor,), (perfect,)])
        self.assertEqual(self.texts.spell(sentence).text(), "sumulat gesulatt.")
        latin = self.project.scripts.add_from_preset("Latin")
        orthography = self.language.orthographies.add("Romanization", latin)
        for symbol in ("s", "u", "l", "m", "g", "e", "t", "a"):
            orthography.add_rule(symbol, orthography.parse_graphemes(symbol))
        self.assertEqual(self.texts.spell(sentence, orthography).text(), "sumulat gesulatt.")

    def test_a_word_whose_values_no_longer_fit_is_flagged(self):
        sentence = self.cats_see()
        self.grammar.remove_value(self.plural)
        resolved = self.texts.resolve(sentence)[0]
        self.assertFalse(resolved.fits_paradigm)
        self.assertIsNone(resolved.cell)
        # It falls back to the Entry's own Form.
        self.assertEqual(str(resolved.form), "ʃat")

    def test_spelled_in_an_orthography_with_gaps_marked(self):
        orthography = self.alphabet()
        sentence = self.cats_see()
        spelled = self.texts.spell(sentence, orthography)
        self.assertEqual(spelled.text(), "shati mira.")
        self.assertTrue(spelled.is_complete)
        orthography.remove_rule(next(r for r in orthography.rules if r.phonemes == ("r",)))
        spelled = self.texts.spell(sentence, orthography)
        self.assertEqual(spelled.text(), "shati mi?a.")
        self.assertEqual([t.text for t in spelled.gaps], ["mi?a"])
        self.assertFalse(spelled.is_complete)
        # IPA when there's no Orthography.
        self.assertIsNone(self.texts.spell(sentence).tokens[0].spelling)

    def test_switch_between_orthographies(self):
        roman = self.alphabet()
        cyrillic = self.project.scripts.add_from_preset("Cyrillic")
        native = self.language.orthographies.add("Native", cyrillic)
        for phonemes, text in (("ʃ", "ш"), ("a", "а"), ("t", "т"), ("i", "и")):
            native.add_rule(phonemes, native.parse_graphemes(text))
        sentence = self.cats_see()
        self.assertEqual(self.texts.spell(sentence, roman).text(), "shati mira.")
        self.assertEqual(self.texts.spell(sentence, native).text(), "шати ?и?а.")
        with self.assertRaises(KeyError):
            self.texts.spell(sentence, self.project.add_language("Otherish").orthographies.add("X", cyrillic))

    def test_punctuation_sits_against_its_word(self):
        self.assertEqual(join_tokens([("¿", True), ("a", False), ("b", False), ("?", True), ("«", True), ("c", False), ("»", True), (".", True)]),
                         "¿a b? «c».")

    def test_parse_matches_entries_and_inflected_forms(self):
        tokens = self.texts.parse("ʃati mira, ʃat?")
        self.assertEqual(tokens, (WordToken(self.cat.id, (self.plural.id,)), WordToken(self.sees.id), PunctuationToken(","),
                                  WordToken(self.cat.id, (self.singular.id,)), PunctuationToken("?")))

    def test_parse_matches_spellings_too(self):
        orthography = self.alphabet()
        self.assertEqual(self.texts.parse("Shati MIRA"), (WordToken(self.cat.id, (self.plural.id,)), WordToken(self.sees.id)))
        # An Orthography that isn't primary can be asked for by name.
        self.assertEqual(self.texts.parse("shati", orthography)[0], WordToken(self.cat.id, (self.plural.id,)))

    def test_typing_a_word_not_in_the_lexicon_flags_it(self):
        text = self.texts.add("Story")
        sentence = text.add_sentence(self.texts.parse("ʃati dupa."))
        self.assertEqual(sentence.tokens[1], UnknownWordToken("dupa"))
        spelled = self.texts.spell(sentence)
        self.assertEqual([t.text for t in spelled.unknown], ["dupa"])
        self.assertFalse(spelled.is_complete)
        self.assertEqual(spelled.text(), "ʃati dupa.")

    def test_coin_an_unknown_word(self):
        story = self.texts.add("Story")
        one = story.add_sentence(self.texts.parse("dupa ʃati dupa"))
        two = self.texts.add("Poem").add_sentence(self.texts.parse("Dupa."))
        entry = self.texts.coin("dupa", "dupa", ["dog"])
        self.assertIn(entry, self.lexicon)
        self.assertEqual(entry.glosses, ("dog",))
        self.assertEqual(one.tokens[0], WordToken(entry.id))
        self.assertEqual(one.tokens[2], WordToken(entry.id))
        self.assertEqual(two.tokens[0], WordToken(entry.id))
        self.assertEqual(self.texts.spell(one).text(), "dupa ʃati dupa")
        with self.assertRaises(ValueError):
            self.texts.coin("x", "", ["nothing"])
        with self.assertRaises(ValueError):
            self.texts.coin("x", "x", [])

    def test_candidates_list_homophones(self):
        other = self.lexicon.add("mira", ["look"])
        self.assertEqual(self.texts.candidates("mira"), [WordToken(self.sees.id), WordToken(other.id)])
        self.assertEqual(self.texts.parse("mira")[0], WordToken(self.sees.id))
        self.assertEqual(self.texts.candidates("nope"), [])
        # Typing the Sentence again keeps the one picked by hand.
        picked = (WordToken(self.cat.id, (self.plural.id,)), WordToken(other.id))
        self.assertEqual(self.texts.parse("ʃati mira", keep=picked), picked)
        self.assertEqual(self.texts.parse("mira ʃati", keep=picked)[0], WordToken(self.sees.id))

    def test_using_an_entry(self):
        text = self.texts.add("Story")
        sentence = self.cats_see(text)
        text.add_sentence([WordToken(self.sees.id)])
        self.assertEqual(self.texts.using(self.cat), [(text, sentence)])
        self.assertEqual(len(self.texts.using(self.sees)), 2)

    def test_removing_an_entry_turns_its_words_into_unknown_words(self):
        sentence = self.cats_see()
        self.lexicon.remove(self.cat)
        self.assertEqual(sentence.tokens[0], UnknownWordToken("ʃat"))
        self.assertEqual(self.texts.using(self.sees)[0][1], sentence)
        # And it saves.
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))

    def test_unfinished_entry_shows_a_placeholder(self):
        unfinished = self.lexicon.add_generated(Form())
        sentence = self.texts.add("Story").add_sentence([WordToken(unfinished.id)])
        self.assertEqual(self.texts.spell(sentence).text(), NO_FORM)
        # Removing it keeps its place, named by its Gloss since it has no Form.
        self.lexicon.edit(unfinished, glosses=["thing"])
        self.lexicon.remove(unfinished)
        self.assertEqual(sentence.tokens, (UnknownWordToken("thing"),))

    def test_round_trip(self):
        self.alphabet()
        story = self.texts.add("Story")
        self.cats_see(story)
        story.add_sentence(self.texts.parse("¿dupa mira?"), "Does the dog see?")
        story.add_sentence()
        self.texts.move(self.texts.add("Poem"), 0)
        story.move_sentence(story.sentences[2], 0)
        loaded = self.round_trip()
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        language = loaded.languages[0]
        orthography = language.orthographies.primary
        self.assertEqual([language.texts.spell(s, orthography).text() for s in language.texts.find("Story").sentences],  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
                         ["", "shati mira.", "¿dupa mira?"])
        self.assertFalse(loaded.is_dirty)

    def test_ids_are_stable_and_never_reused(self):
        text = self.texts.add("Story")
        sentence = self.cats_see(text)
        text.remove_sentence(sentence)
        self.texts.remove(text)
        loaded = self.round_trip()
        new = loaded.languages[0].texts.add("New")
        self.assertGreater(new.add_sentence().id, max(text.id, sentence.id))

    def test_edits_save_as_patches(self):
        text = self.texts.add("Story")
        sentence = self.cats_see(text)
        gone = self.texts.add("Gone")
        gone.add_sentence()
        # A bigger file, so the patch doesn't get compacted straight away.
        self.project.scripts.add_from_preset("Cyrillic")
        self.project.scripts.add_from_preset("Greek")
        self.project.save(self.file)
        self.assertFalse(self.project.is_dirty)
        self.texts.rename(text, "Tale")
        text.set_tokens(sentence, [WordToken(self.sees.id), PunctuationToken("!")])
        text.set_translation(sentence, "See!")
        text.add_sentence([UnknownWordToken("x")], index=0)
        self.texts.remove(gone)
        self.assertTrue(self.project.is_dirty)
        self.project.save(self.file)
        self.assertGreater(FileContents.read(self.file).patch_bytes, 0)
        loaded = Project.load(self.file)
        self.assertEqual(snapshot(loaded), snapshot(self.project))
        self.assertFalse(self.project.is_dirty)

    def test_file_without_texts_loads(self):
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        self.assertEqual(contents.records(ChunkType.TEXTS), [])
        self.assertEqual(contents.records(ChunkType.SENTENCES), [])
        self.assertEqual(len(Project.load(self.file).languages[0].texts), 0)

    def test_removed_value_loads_as_a_word_that_doesnt_fit(self):
        sentence = self.cats_see()
        self.grammar.remove_value(self.plural)
        loaded = self.round_trip()
        language = loaded.languages[0]
        loaded_sentence = language.texts.find("Story").get_sentence(sentence.id)  # pyright: ignore[reportOptionalMemberAccess]  None would fail the test anyway.
        self.assertFalse(language.texts.resolve(loaded_sentence)[0].fits_paradigm)  # pyright: ignore[reportArgumentType]  Same.

    def corrupt(self, change):
        # Save two Texts with a Sentence, break the file with `change`, and check it won't load.
        sentence = self.cats_see()
        self.texts.add("Other")
        self.project.save(self.file)
        contents = FileContents.read(self.file)
        change(contents, sentence)
        contents.write(self.file)
        with self.assertRaises(CorruptFileError):
            Project.load(self.file)

    def test_text_of_a_missing_language_is_corrupt(self):
        def change(contents, sentence):
            contents._records[ChunkType.TEXTS][self.texts.find("Story").id].language_id = 9999  # pyright: ignore[reportOptionalMemberAccess]  It's there.
        self.corrupt(change)

    def test_texts_with_the_same_name_are_corrupt(self):
        def change(contents, sentence):
            records = contents.records(ChunkType.TEXTS)
            records[1].name = records[0].name
        self.corrupt(change)

    def test_nameless_text_is_corrupt(self):
        def change(contents, sentence):
            contents.records(ChunkType.TEXTS)[0].name = 0
        self.corrupt(change)

    def test_sentence_of_a_missing_text_is_corrupt(self):
        def change(contents, sentence):
            contents._records[ChunkType.SENTENCES][sentence.id].text_id = 9999
        self.corrupt(change)

    def test_word_of_a_missing_entry_is_corrupt(self):
        def change(contents, sentence):
            contents._records[ChunkType.SENTENCES][sentence.id].tokens[0].word.entry_id = 9999
        self.corrupt(change)

    def test_token_of_no_kind_is_corrupt(self):
        def change(contents, sentence):
            contents._records[ChunkType.SENTENCES][sentence.id].tokens.append(pb.SentenceToken())
        self.corrupt(change)

    def test_blank_punctuation_is_corrupt(self):
        def change(contents, sentence):
            contents._records[ChunkType.SENTENCES][sentence.id].tokens[2].punctuation = 0
        self.corrupt(change)

    def test_chunks_are_critical(self):
        # An older app that doesn't know Texts has to refuse the file instead of dropping them.
        self.assertEqual(ChunkType.TEXTS % 2, 1)
        self.assertEqual(ChunkType.SENTENCES % 2, 1)

if __name__ == "__main__":
    unittest.main()
