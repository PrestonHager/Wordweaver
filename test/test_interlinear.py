# test/test_interlinear.py

import unittest

# Add the parent directory to the path so we can import the module we want to test
import sys
from os import path
sys.path.append(path.abspath(path.join(path.dirname(__file__), '../src')))

from conventions import Capitalization, WordBreak
from interlinear import PRIMARY, display_width, interlinear_gloss
from lexicon import AffixType, Form, MorphemeRole
from texts import PunctuationToken, UnknownWordToken, WordToken
from wordweaver_project import Project

class TestInterlinearGloss(unittest.TestCase):
    def setUp(self):
        # A small fixed Language. Nouns mark number with the suffix -i, and verbs mark past plural with one fused suffix, -nu.
        self.project = Project("Test Project")
        self.language = self.project.add_language("Testish")
        self.lexicon = self.language.lexicon
        self.grammar = self.language.grammar
        self.texts = self.language.texts
        self.text = self.texts.add("Story")
        for symbol in ("ʃ", "a", "t", "m", "i", "r", "n", "u", "o", "l", "s", "w", "e", "g", "p"):
            self.language.inventory.add(symbol)

        self.noun = self.grammar.add_part_of_speech("noun")
        self.number = self.grammar.add_category("number", [self.noun])
        self.singular = self.grammar.add_value(self.number, "singular")
        self.plural = self.grammar.add_value(self.number, "plural")
        self.plural_suffix = self.affix("i", "PL", AffixType.SUFFIX)
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.noun), [self.plural], self.plural_suffix)
        self.cat = self.lexicon.add(Form(["ʃ", "a", "t"]), ["cat"])
        self.grammar.set_part_of_speech(self.cat, self.noun)

        self.verb = self.grammar.add_part_of_speech("verb")
        self.tense = self.grammar.add_category("tense", [self.verb])
        self.present = self.grammar.add_value(self.tense, "present")
        self.past = self.grammar.add_value(self.tense, "past")
        self.verb_number = self.grammar.add_category("verb number", [self.verb])
        self.verb_singular = self.grammar.add_value(self.verb_number, "singular")
        self.verb_plural = self.grammar.add_value(self.verb_number, "plural")
        self.past_plural_suffix = self.affix("nu", "PST.PL", AffixType.SUFFIX)
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [self.past, self.verb_plural], self.past_plural_suffix)
        self.see = self.lexicon.add("mira", ["see"])
        self.grammar.set_part_of_speech(self.see, self.verb)

    def affix(self, form, gloss, affix_type):
        affix = self.lexicon.add(form, [gloss])
        self.lexicon.set_morpheme_role(affix, MorphemeRole.AFFIX, affix_type)
        return affix

    def romanization(self):
        latin = self.project.scripts.add_from_preset("Latin")
        orthography = self.language.orthographies.add("Romanization", latin)
        for phoneme in ("a", "t", "m", "i", "r", "n", "u", "o", "l", "s", "w", "e"):
            orthography.add_rule(phoneme, orthography.parse_graphemes(phoneme))
        orthography.add_rule("ʃ", orthography.parse_graphemes("sh"))
        return orthography

    def cats_saw(self):
        return self.text.add_sentence([WordToken(self.cat.id, (self.plural.id,)), WordToken(self.see.id, (self.past.id, self.verb_plural.id)),
                                       PunctuationToken(".")], "The cats saw.")

    def test_lines_of_an_inflected_sentence(self):
        self.romanization()
        gloss = interlinear_gloss(self.language, self.cats_saw())
        self.assertEqual(gloss.lines(), ("shati miranu.", "ʃat-i mira-nu", "cat-PL see-PST.PL", "‘The cats saw.’"))
        self.assertEqual(gloss.aligned_lines(), ("shati   miranu.",
                                                 "ʃat-i   mira-nu",
                                                 "cat-PL  see-PST.PL",
                                                 "‘The cats saw.’"))
        self.assertEqual(str(gloss), "shati   miranu.\nʃat-i   mira-nu\ncat-PL  see-PST.PL\n‘The cats saw.’")
        self.assertEqual([(w.text, w.morphemes, w.gloss) for w in gloss.words],
                         [("shati", "ʃat-i", "cat-PL"), ("miranu.", "mira-nu", "see-PST.PL")])
        self.assertTrue(gloss.is_complete)

    def test_word_columns_follow_the_orthographys_conventions(self):
        # #105's capitals and punctuation Graphemes show in the word columns too, so they agree with the first line.
        romanization = self.romanization()
        conventions = romanization.conventions
        conventions.capitalization = Capitalization.SENTENCE_START
        conventions.set_punctuation(".", [romanization.script.add_grapheme(0x0589)])
        conventions.set_punctuation("¿", [romanization.script.add_grapheme(0x00A1)])
        sentence = self.cats_saw()
        gloss = interlinear_gloss(self.language, sentence)
        self.assertEqual(gloss.lines()[0], "Shati miranu։")
        self.assertEqual([w.text for w in gloss.words], ["Shati", "miranu։"])
        self.assertEqual(" ".join(w.text for w in gloss.words), gloss.text)
        # An opening mark still goes against its word, even written with another Grapheme.
        question = self.text.add_sentence([PunctuationToken("¿"), WordToken(self.cat.id, (self.plural.id,)), PunctuationToken(".")])
        self.assertEqual([w.text for w in interlinear_gloss(self.language, question).words], ["¡Shati։"])
        # A mark the conventions leave out isn't in its column either.
        conventions.set_punctuation(".", [])
        self.assertEqual([w.text for w in interlinear_gloss(self.language, sentence).words], ["Shati", "miranu"])
        # The word break only goes between columns in the first line.
        conventions.set_word_break(WordBreak.SEPARATOR, romanization.script.add_grapheme(0x00B7))
        gloss = interlinear_gloss(self.language, sentence)
        self.assertEqual(gloss.lines()[0], "Shati·miranu")
        self.assertEqual([w.text for w in gloss.words], ["Shati", "miranu"])
        # IPA has no conventions.
        self.assertEqual([w.text for w in interlinear_gloss(self.language, sentence, None).words], ["ʃati", "miranu."])

    def test_first_line_uses_the_primary_orthography_or_the_one_picked(self):
        sentence = self.cats_saw()
        # With no Orthography yet, it's written in IPA.
        self.assertEqual(interlinear_gloss(self.language, sentence).text, "ʃati miranu.")
        romanization = self.romanization()
        self.assertIs(interlinear_gloss(self.language, sentence, PRIMARY).orthography, romanization)
        ipa = interlinear_gloss(self.language, sentence, None)
        self.assertIsNone(ipa.orthography)
        self.assertEqual(ipa.lines()[:3], ("ʃati miranu.", "ʃat-i mira-nu", "cat-PL see-PST.PL"))

    def test_values_with_no_affix_go_on_the_root_with_a_period(self):
        sentence = self.text.add_sentence([WordToken(self.cat.id, (self.singular.id,)), WordToken(self.see.id, (self.present.id, self.verb_singular.id))])
        gloss = interlinear_gloss(self.language, sentence)
        self.assertEqual(gloss.lines()[1:3], ("ʃat mira", "cat.SG see.PRS.SG"))

    def test_word_with_no_paradigm_is_glossed_by_its_first_definitions_first_gloss(self):
        thing = self.lexicon.add("lo", ["come out", "leave"])
        self.lexicon.add_definition(thing, ["exit"])
        sentence = self.text.add_sentence([WordToken(thing.id)])
        # A Gloss of several words is joined with periods, so the columns stay one word each.
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[1:3], ("lo", "come.out"))

    def test_prefixes_and_stacked_suffixes(self):
        definiteness = self.grammar.add_category("definiteness", [self.noun])
        self.grammar.add_value(definiteness, "indefinite")
        definite = self.grammar.add_value(definiteness, "definite")
        definite_prefix = self.affix("lo", "DEF", AffixType.PREFIX)
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.noun), [definite], definite_prefix)
        sentence = self.text.add_sentence([WordToken(self.cat.id, (self.plural.id, definite.id))])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[:3], ("loʃati", "lo-ʃat-i", "DEF-cat-PL"))

    def test_value_without_an_abbreviation_shows_its_name_in_capitals(self):
        self.grammar.set_abbreviation(self.plural, "")
        sentence = self.text.add_sentence([WordToken(self.cat.id, (self.plural.id,))])
        self.assertEqual(interlinear_gloss(self.language, sentence).gloss_line, "cat-PLURAL")

    def test_root_change_goes_on_with_a_backslash(self):
        self.grammar.add_root_change_rule(self.grammar.default_inflection_class(self.verb), [self.past], "i", "e")
        sentence = self.text.add_sentence([WordToken(self.see.id, (self.past.id, self.verb_singular.id)),
                                           WordToken(self.see.id, (self.past.id, self.verb_plural.id))])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[1:3], ("mera mera-nu", "see.SG\\PST see\\PST-PST.PL"))

    def test_irregular_form_is_not_split(self):
        self.grammar.set_irregular_form(self.see, [self.past, self.verb_plural], "wesu")
        sentence = self.text.add_sentence([WordToken(self.see.id, (self.past.id, self.verb_plural.id))])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[1:3], ("wesu", "see.PST.PL"))

    def test_word_built_from_morphemes_is_split_into_them(self):
        un = self.affix("u", "not", AffixType.PREFIX)
        sun = self.lexicon.add("sol", ["sun"])
        self.lexicon.set_morpheme_role(sun, MorphemeRole.ROOT)
        unsun = self.lexicon.add("usol", ["night"])
        self.lexicon.set_morphemes(unsun, [un, sun])
        self.grammar.set_part_of_speech(unsun, self.noun)
        sentence = self.text.add_sentence([WordToken(unsun.id, (self.plural.id,))])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[1:3], ("u-sol-i", "not-sun-PL"))
        # Once the Forms don't add up any more, like after a Sound Change, the word is shown whole with its own Gloss.
        self.lexicon.edit(unsun, form="osol")
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[1:3], ("osol-i", "night-PL"))

    def test_infix_goes_in_angle_brackets(self):
        write = self.lexicon.add("sulat", ["write"])
        self.lexicon.set_morpheme_role(write, MorphemeRole.ROOT)
        actor = self.affix("um", "AV", AffixType.INFIX)
        wrote = self.lexicon.add("sumulat", ["wrote"])
        self.lexicon.set_morphemes(wrote, [write, actor])
        sentence = self.text.add_sentence([WordToken(wrote.id)])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[1:3], ("s<um>ulat", "write<AV>"))

    def test_circumfix_goes_around_with_its_gloss_on_both_sides(self):
        # An Inflection rule with a split circumfix (#184): lo-…-n marks the past singular, like ge-spiel-t.
        circumfix = self.affix("lon", "PST.SG", AffixType.CIRCUMFIX)
        self.lexicon.set_circumfix_split(circumfix, 2)
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [self.past, self.verb_singular], circumfix)
        sentence = self.text.add_sentence([WordToken(self.see.id, (self.past.id, self.verb_singular.id))])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[:3], ("lomiran", "lo-mira-n", "PST.SG-see-PST.SG"))
        # A word built from Morphemes with a circumfix is split around its stem too.
        sun = self.lexicon.add("sol", ["sun"])
        self.lexicon.set_morpheme_role(sun, MorphemeRole.ROOT)
        made = self.affix("ue", "MADE", AffixType.CIRCUMFIX)
        self.lexicon.set_circumfix_split(made, 1)
        sunny = self.lexicon.add("usole", ["sunny"])
        self.lexicon.set_morphemes(sunny, [sun, made])
        word = self.text.add_sentence([WordToken(sunny.id)])
        self.assertEqual(interlinear_gloss(self.language, word).lines()[1:3], ("u-sol-e", "MADE-sun-MADE"))
        # Until a circumfix is split, it can't be placed, so the word stays whole.
        self.lexicon.set_circumfix_split(made, None)
        self.assertEqual(interlinear_gloss(self.language, word).lines()[1:3], ("usole", "sunny"))

    def circumfix(self):
        # ge-…-t, like the German participle.
        participle = self.affix("get", "PTCP", AffixType.CIRCUMFIX)
        self.lexicon.set_circumfix_split(participle, 2)
        return participle

    def test_circumfix_in_a_word_is_glossed_on_both_sides(self):
        play = self.lexicon.add("spil", ["play"])
        self.lexicon.set_morpheme_role(play, MorphemeRole.ROOT)
        played = self.lexicon.add("gespilt", ["played"])
        self.lexicon.set_morphemes(played, [play, self.circumfix()])
        sentence = self.text.add_sentence([WordToken(played.id)])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[1:3], ("ge-spil-t", "PTCP-play-PTCP"))

    def test_circumfix_put_on_by_inflection_is_glossed_on_both_sides(self):
        participle = self.grammar.add_value(self.tense, "participle")
        self.grammar.add_inflection_rule(self.grammar.default_inflection_class(self.verb), [participle], self.circumfix())
        sentence = self.text.add_sentence([WordToken(self.see.id, (participle.id, self.verb_singular.id))])
        self.assertEqual(interlinear_gloss(self.language, sentence).lines()[:3], ("gemirat", "ge-mira-t", "PTCP-see.SG-PTCP"))

    def test_unknown_words_and_punctuation(self):
        sentence = self.text.add_sentence([PunctuationToken("¿"), UnknownWordToken("Blorp"), WordToken(self.see.id, (self.present.id, self.verb_singular.id)),
                                           PunctuationToken("?"), PunctuationToken("!")])
        gloss = interlinear_gloss(self.language, sentence)
        # Opening punctuation sits with the word after it, and closing punctuation with the word before.
        self.assertEqual([w.text for w in gloss.words], ["¿Blorp", "mira?!"])
        self.assertEqual(gloss.lines()[1:3], ("Blorp mira", "? see.PRS.SG"))
        self.assertTrue(gloss.words[0].is_unknown)
        self.assertFalse(gloss.is_complete)

    def test_sentence_of_only_punctuation_or_nothing(self):
        gloss = interlinear_gloss(self.language, self.text.add_sentence([PunctuationToken("…")]))
        self.assertEqual([(w.text, w.morphemes, w.gloss) for w in gloss.words], [("…", "", "")])
        self.assertEqual(gloss.lines(), ("…", "", "", ""))
        empty = interlinear_gloss(self.language, self.text.add_sentence([]))
        self.assertEqual(empty.words, ())
        self.assertEqual(str(empty), "")

    def test_spelling_gaps_are_flagged(self):
        romanization = self.romanization()
        romanization.remove_rule(romanization.rules[-1])
        gloss = interlinear_gloss(self.language, self.cats_saw())
        self.assertTrue(gloss.words[0].has_gaps)
        self.assertFalse(gloss.words[1].has_gaps)
        self.assertEqual(gloss.words[0].morphemes, "ʃat-i")

    def test_word_that_no_longer_fits_its_paradigm(self):
        sentence = self.cats_saw()
        # Taking the Category off verbs leaves the past plural word with Values its Paradigm doesn't have.
        self.grammar.unlink_category(self.verb_number, self.verb)
        gloss = interlinear_gloss(self.language, sentence)
        self.assertFalse(gloss.words[1].fits_paradigm)
        self.assertEqual(gloss.words[1].gloss, "see.PST.PL")

    def test_columns_line_up_wide_and_combining_letters(self):
        self.assertEqual(display_width("字a"), 3)
        self.assertEqual(display_width("ẽ"), 1)
        self.assertEqual(display_width("ẽ"), 1)

if __name__ == '__main__':
    unittest.main()
