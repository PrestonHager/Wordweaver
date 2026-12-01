# test/test_translator_llm.py
#
# The optional LLM sense picker and smoother (#280). Every test uses a fake client, so nothing is ever sent anywhere.

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QSettings

from texts import WordToken
from translator import AnalyzedSentence, FixedAnalyzer, Role, Translator
from translator import llm
from translator.backward import EnglishRealizer
from translator.llm import (DEFAULT_MODEL, MAX_CANDIDATES, SENSE_SCHEMA, AnthropicClient, LlmError, LlmRealizer, LlmSensePicker, api_key,
                            sense_prompt, smoothing_prompt)
from translator.settings import TranslatorSettings
import test.test_translator as fixtures  # pyright: ignore[reportMissingImports]  Run from the repo root, like unittest discover.
from test.test_translator import BIG, DOG, MONEY_BANK, RIVER_BANK, SEE, dog_sees_bank, full_stop, oewn, word  # pyright: ignore[reportMissingImports]

class FakeClient:
    """An LlmClient that answers with what it was given, and remembers every prompt."""

    def __init__(self, answer: object = None, error: Exception | None = None):
        self.answer = answer
        self.error = error
        self.calls: list[tuple[str, str, dict]] = []

    def complete(self, system, prompt, schema):
        self.calls.append((system, prompt, schema))
        if self.error is not None:
            raise self.error
        return self.answer if isinstance(self.answer, str) else json.dumps(self.answer)

def picks(*items: tuple[int, int, str]) -> dict:
    return {"picks": [{"word": w, "sense": s, "explanation": e} for w, s, e in items]}

# "bank" is the sentence's fifth token, so it's word 5, and the river sense is its second.
RIVER_PICK = picks((5, 2, "A dog is more likely to see a river bank."))

class TestSensePrompt(unittest.TestCase):
    def test_it_holds_the_sentence_and_the_ambiguous_words_senses(self):
        prompt = sense_prompt(dog_sees_bank(MONEY_BANK, RIVER_BANK))
        self.assertEqual(prompt, "\n".join([
            "Sentence: The dog sees the bank.",
            "",
            "Words:",
            "5. bank",
            f"   1. {MONEY_BANK.label()}",
            f"   2. {RIVER_BANK.label()}",
        ]))
        # Words with one sense aren't asked about, so their senses aren't sent.
        self.assertNotIn(DOG.gloss, prompt)
        self.assertNotIn(SEE.gloss, prompt)

    def test_a_lemma_unlike_the_word_is_given(self):
        sentence = AnalyzedSentence("It runs.", (word("It", "PRON"), word("runs", "VERB", SEE, BIG, lemma="run", role=Role.VERB), full_stop()))
        self.assertIn("2. runs (dictionary form: run)", sense_prompt(sentence))

    def test_only_the_most_likely_senses_go_in(self):
        many = tuple(oewn(f"test-{i:08}-n", "bank", "n", f"meaning number {i}") for i in range(MAX_CANDIDATES + 5))
        prompt = sense_prompt(dog_sees_bank(*many))
        self.assertIn(f"meaning number {MAX_CANDIDATES - 1}", prompt)
        self.assertNotIn(f"meaning number {MAX_CANDIDATES}\n", prompt + "\n")

def translator_fixture(test: unittest.TestCase):
    # test_translator's Language: "bank" has an Entry for each sense, riva for the river and banko for the money.
    # Its TestCase is only used for its setUp, and imported as a module, so its own tests aren't run again here.
    base = fixtures.TestTranslator("setUp")
    base.setUp()
    test.addCleanup(base.tearDown)
    return base

class TestLlmSensePicker(unittest.TestCase):
    def setUp(self):
        base = translator_fixture(self)
        self.project, self.language, self.lexicon = base.project, base.language, base.lexicon
        self.analyzer, self.shore = base.analyzer, base.shore

    def translate(self, client: FakeClient, *bank):
        self.analyzer.add("The dog sees the bank.", dog_sees_bank(*bank))
        self.picker = LlmSensePicker(client)
        return Translator(self.language, self.analyzer, self.picker).translate_forward("The dog sees the bank.")

    def bank(self, result):
        return next(w for w in result.sentences[0].words if w.source.text == "bank")

    def test_the_llms_pick_and_explanation_are_used(self):
        client = FakeClient(RIVER_PICK)
        result = self.translate(client, MONEY_BANK, RIVER_BANK)
        bank = self.bank(result)
        self.assertEqual(bank.sense, RIVER_BANK)
        self.assertIs(bank.entry, self.shore)
        self.assertEqual(bank.pick.explanation, "A dog is more likely to see a river bank.")
        self.assertIsNone(self.picker.last_error)
        self.assertEqual(len(client.calls), 1)
        # The words it wasn't asked about keep the built-in pick, with no explanation.
        dog = next(w for w in result.sentences[0].words if w.source.text == "dog")
        self.assertEqual((dog.sense, dog.pick.explanation), (DOG, ""))

    def test_the_prompt_holds_nothing_else_from_the_project(self):
        # Make the Project's own words easy to spot, then check none of them is sent.
        self.project.name = "Secret Project Name"
        self.language.name = "Secretish"
        self.lexicon.add("zorblat", ["hidden-gloss"])
        client = FakeClient(RIVER_PICK)
        self.translate(client, MONEY_BANK, RIVER_BANK)
        system, prompt, schema = client.calls[0]
        self.assertEqual(prompt, sense_prompt(dog_sees_bank(MONEY_BANK, RIVER_BANK)))
        self.assertIs(schema, SENSE_SCHEMA)
        sent = system + prompt + json.dumps(schema)
        for private in ("Secret Project Name", "Secretish", "Testish", "zorblat", "hidden-gloss", "kani", "mira", "riva", "banko", "gran"):
            self.assertNotIn(private, sent)

    def test_no_ambiguous_word_asks_nothing(self):
        client = FakeClient(RIVER_PICK)
        result = self.translate(client, RIVER_BANK)
        self.assertEqual(client.calls, [])
        self.assertEqual(self.bank(result).sense, RIVER_BANK)

    def test_a_failure_falls_back_to_the_top_sense(self):
        client = FakeClient(error=LlmError("Couldn't reach Anthropic."))
        result = self.translate(client, MONEY_BANK, RIVER_BANK)
        self.assertEqual(self.bank(result).sense, MONEY_BANK)
        self.assertEqual(self.bank(result).pick.explanation, "")
        self.assertEqual(str(self.picker.last_error), "Couldn't reach Anthropic.")

    def test_an_answer_that_isnt_json_falls_back(self):
        result = self.translate(FakeClient("Sure! The river one."), MONEY_BANK, RIVER_BANK)
        self.assertEqual(self.bank(result).sense, MONEY_BANK)
        self.assertIn("valid JSON", str(self.picker.last_error))
        result = self.translate(FakeClient({"answer": 2}), MONEY_BANK, RIVER_BANK)
        self.assertIn("expected form", str(self.picker.last_error))

    def test_a_pick_out_of_range_keeps_that_words_built_in_sense(self):
        # A sense that isn't listed, and a word that wasn't asked about, are ignored, without failing the rest.
        result = self.translate(FakeClient(picks((5, 9, "no such sense"), (2, 1, "not asked"))), MONEY_BANK, RIVER_BANK)
        self.assertEqual(self.bank(result).sense, MONEY_BANK)
        self.assertIsNone(self.picker.last_error)

class TestLlmRealizer(unittest.TestCase):
    def setUp(self):
        test = translator_fixture(self)
        self.language = test.language
        text = self.language.texts.add("Story")
        self.sentence = text.add_sentence((WordToken(test.dog.id), WordToken(test.shore.id), WordToken(test.sees.id)), "")

    def back(self, client: FakeClient):
        self.realizer = LlmRealizer(client, EnglishRealizer())
        return Translator(self.language, FixedAnalyzer()).translate_back(self.sentence, "en", self.realizer)

    def test_the_free_translation_is_smoothed(self):
        client = FakeClient({"translation": "The dog sees the riverbank."})
        back = self.back(client)
        self.assertEqual(back.free_translation, "The dog sees the riverbank.")
        _system, prompt, _schema = client.calls[0]
        draft = Translator(self.language, FixedAnalyzer()).translate_back(self.sentence, "en").free_translation
        # Only the gloss line and the rule-based draft go in.
        self.assertEqual(prompt, smoothing_prompt(back.words, draft))
        self.assertEqual(prompt, f"Gloss: {back.gloss_line}\nRough translation: {draft}")
        for private in ("Testish", "Test Project", "Story", "kani", "riva", "mira"):
            self.assertNotIn(private, prompt)

    def test_a_failure_keeps_the_built_in_translation(self):
        back = self.back(FakeClient(error=LlmError("No network")))
        self.assertEqual(back.free_translation, Translator(self.language, FixedAnalyzer()).translate_back(self.sentence, "en").free_translation)
        self.assertEqual(str(self.realizer.last_error), "No network")

class FakeSdk:
    """Stands in for the anthropic module, recording the request and giving back a set response."""

    class AnthropicError(Exception):
        pass

    class APIConnectionError(AnthropicError):
        pass

    class APIStatusError(AnthropicError):
        def __init__(self, message="", status_code=500):
            super().__init__(message)
            self.message, self.status_code = message, status_code

    class AuthenticationError(APIStatusError):
        pass

    def __init__(self, response=None, error: Exception | None = None):
        self.response = response
        self.error = error
        self.made: list[dict] = []
        self.requests: list[dict] = []

    def Anthropic(self, **options):
        self.made.append(options)
        sdk = self

        class Messages:
            def create(self, **request):
                sdk.requests.append(request)
                if sdk.error is not None:
                    raise sdk.error
                return sdk.response
        return SimpleNamespace(messages=Messages())

def response(text: str, stop: str = "end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)])

class TestAnthropicClient(unittest.TestCase):
    def test_a_request(self):
        sdk = FakeSdk(response('{"picks": []}'))
        client = AnthropicClient("claude-test-model", key="sk-test", sdk=sdk)
        self.assertEqual(client.complete("system text", "prompt text", SENSE_SCHEMA), '{"picks": []}')
        self.assertEqual(sdk.made[0]["api_key"], "sk-test")
        request = sdk.requests[0]
        self.assertEqual(request["model"], "claude-test-model")
        self.assertEqual(request["system"], "system text")
        self.assertEqual(request["messages"], [{"role": "user", "content": "prompt text"}])
        self.assertEqual(request["output_config"]["format"], {"type": "json_schema", "schema": SENSE_SCHEMA})

    def test_the_default_model(self):
        self.assertEqual(DEFAULT_MODEL, "claude-sonnet-5-5")
        self.assertEqual(AnthropicClient().model, DEFAULT_MODEL)
        self.assertEqual(AnthropicClient("").model, DEFAULT_MODEL)

    def test_errors_say_what_went_wrong(self):
        cases = [(FakeSdk.APIConnectionError("down"), "internet"), (FakeSdk.AuthenticationError("bad key", 401), "API key"),
                 (FakeSdk.APIStatusError("overloaded", 529), "(529): overloaded"), (TypeError("no auth"), "no auth")]
        for error, said in cases:
            with self.subTest(said=said), self.assertRaises(LlmError) as raised:
                AnthropicClient(key="sk-test", sdk=FakeSdk(error=error)).complete("s", "p", SENSE_SCHEMA)
            self.assertIn(said, str(raised.exception))
        for stop, said in (("refusal", "declined"), ("max_tokens", "cut off")):
            with self.subTest(stop=stop), self.assertRaises(LlmError) as raised:
                AnthropicClient(key="sk-test", sdk=FakeSdk(response("{", stop))).complete("s", "p", SENSE_SCHEMA)
            self.assertIn(said, str(raised.exception))

    def test_without_the_sdk_it_says_how_to_install_it(self):
        with mock.patch.dict(sys.modules, {"anthropic": None}), self.assertRaises(LlmError) as raised:
            AnthropicClient(key="sk-test").complete("s", "p", SENSE_SCHEMA)
        self.assertIn("isn't installed", str(raised.exception))

class TestApiKey(unittest.TestCase):
    def test_it_comes_from_the_environment_first(self):
        keyring = mock.Mock()
        keyring.get_password.return_value = "sk-from-keyring"
        with mock.patch.object(llm, "_keyring", return_value=keyring):
            with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-from-env"}):
                self.assertEqual(api_key(), "sk-from-env")
            with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
                self.assertEqual(api_key(), "sk-from-keyring")
                keyring.get_password.assert_called_with(llm.KEYRING_SERVICE, llm.KEYRING_USER)
        with mock.patch.object(llm, "_keyring", return_value=None), mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            self.assertIsNone(api_key())

    def test_saving_needs_the_keyring_package(self):
        with mock.patch.object(llm, "_keyring", return_value=None), self.assertRaises(LlmError):
            llm.save_api_key("sk-test")
        keyring = mock.Mock()
        with mock.patch.object(llm, "_keyring", return_value=keyring):
            llm.save_api_key(" sk-test ")
            keyring.set_password.assert_called_with(llm.KEYRING_SERVICE, llm.KEYRING_USER, "sk-test")
            llm.save_api_key("")
            keyring.delete_password.assert_called_with(llm.KEYRING_SERVICE, llm.KEYRING_USER)

class TestTranslatorSettings(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.file = os.path.join(self.temp_dir.name, "settings.ini")

    def settings(self) -> TranslatorSettings:
        return TranslatorSettings(QSettings(self.file, QSettings.Format.IniFormat))

    def test_the_llm_is_off_until_turned_on(self):
        settings = self.settings()
        self.assertFalse(settings.llm_enabled)
        self.assertEqual(settings.llm_model, DEFAULT_MODEL)
        settings.llm_enabled = True
        settings.llm_model = "claude-other"
        settings.settings.sync()
        # It's an app setting, so a fresh read of the same settings file has it.
        again = self.settings()
        self.assertTrue(again.llm_enabled)
        self.assertEqual(again.llm_model, "claude-other")
        again.llm_model = " "
        self.assertEqual(again.llm_model, DEFAULT_MODEL)

    def test_no_api_key_is_stored_in_the_settings(self):
        settings = self.settings()
        settings.llm_enabled = True
        settings.settings.sync()
        self.assertNotIn("key", Path(self.file).read_text().lower())

    def test_its_client_uses_the_model(self):
        settings = self.settings()
        settings.llm_model = "claude-other"
        client = settings.make_client()
        assert isinstance(client, AnthropicClient)
        self.assertEqual(client.model, "claude-other")

if __name__ == "__main__":
    unittest.main()
