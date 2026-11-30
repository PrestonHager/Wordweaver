# translator/llm.py
#
# The optional LLM sense picker (#280, ADR 0010): a second SensePicker that asks a language model which of each word's candidate senses
# is meant, and why, plus a Realizer that asks it to smooth a back-translation's free translation.
#
# It's off by default and only used when the app setting is on (translator/settings.py). The app works fully without it.
# What's sent is only the one sentence being translated and its words' candidate senses, or for smoothing, the one Sentence's
# gloss line and the built-in free translation. Nothing else from the Project goes in: `sense_prompt` and `smoothing_prompt`
# only take those, and test_translator_llm.py checks what they hold.
#
# The provider sits behind the small LlmClient protocol, so others can be added later. AnthropicClient is the one there is,
# using the official `anthropic` SDK, an optional dependency in the `translator` extra. Tests use a fake client, so nothing goes out.
#
# Anything that goes wrong, like no network, no API key, or an answer that doesn't parse, falls back to the built-in pipeline:
# LlmSensePicker to TopSensePicker, and LlmRealizer to the Realizer it wraps. Each keeps why on `last_error`, so the page can say so.

import json
import os
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from translator.analyzer import AnalyzedSentence, SensePick, SensePicker, TopSensePicker
from translator.backward import GlossedWord, Realizer

# The model used until you pick another in the setting. Sonnet is quick and cheap enough to ask once a sentence.
DEFAULT_MODEL = "claude-sonnet-5-5"
# Where the API key comes from, if it isn't in the OS keyring.
API_KEY_VARIABLE = "ANTHROPIC_API_KEY"
# The keyring entry the API key is kept under, when the `keyring` package is installed.
KEYRING_SERVICE = "Wordweaver"
KEYRING_USER = "anthropic-api-key"
# At most this many of a word's candidate senses go in the prompt, the most likely first. Common verbs have dozens,
# and the right one is nearly always near the top, so this keeps the prompt short.
MAX_CANDIDATES = 20
# How long one request can take before it counts as failed, in seconds. The UI waits on a thread, but not forever.
TIMEOUT = 60.0

class LlmError(Exception):
    """The LLM couldn't be asked, or its answer couldn't be used. The message says why, in words to show the user."""

class LlmClient(Protocol):
    """Sends one prompt to a language model and gives back its answer. One method, so other providers are easy to add."""

    def complete(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        """The model's answer to `prompt`, as JSON text matching the JSON Schema `schema`.

        :raises LlmError: If it can't be reached, refuses, or anything else goes wrong.
        """
        ...

def api_key() -> str | None:
    """The API key from the environment, or else the OS keyring if the `keyring` package is installed, or None.

    It's never kept in the Project or in the app's plain settings.
    """
    key = os.environ.get(API_KEY_VARIABLE, "").strip()
    if key:
        return key
    keyring = _keyring()
    if keyring is None:
        return None
    try:
        return keyring.get_password(KEYRING_SERVICE, KEYRING_USER) or None
    except Exception:  # A keyring backend can fail in many ways, like no backend at all. Then there's just no key there.
        return None

def keyring_available() -> bool:
    """Whether an API key can be saved in the OS keyring, which needs the optional `keyring` package."""
    return _keyring() is not None

def save_api_key(key: str):
    """Save the API key in the OS keyring, or delete it there if `key` is blank.

    :raises LlmError: If the `keyring` package isn't installed or the keyring won't take it.
    """
    keyring = _keyring()
    if keyring is None:
        raise LlmError("The keyring package isn't installed, so set the ANTHROPIC_API_KEY environment variable instead.")
    try:
        if key.strip():
            keyring.set_password(KEYRING_SERVICE, KEYRING_USER, key.strip())
        else:
            keyring.delete_password(KEYRING_SERVICE, KEYRING_USER)
    except Exception as e:  # The same: the backend's errors vary, so say what it said.
        raise LlmError(f"The keyring couldn't save it: {e}") from e

def _keyring():
    try:
        import keyring  # pyright: ignore[reportMissingImports]  It's optional.
    except ImportError:
        return None
    return keyring

class AnthropicClient:
    """An LlmClient for Anthropic's Messages API, through the official `anthropic` SDK.

    The SDK is only imported on the first request, so the app runs without it. Answers are constrained to the JSON Schema
    with structured outputs, and thinking is kept to a low effort, since picking a sense is a small job and should be quick.
    """

    def __init__(self, model: str = DEFAULT_MODEL, key: str | None = None, timeout: float = TIMEOUT, sdk: Any = None):
        """
        :param model: str: The model's ID, like claude-sonnet-5-5.
        :param key: str | None: The API key. None uses `api_key()`, and if that finds none, the SDK's own lookup.
        :param sdk: The `anthropic` module. Only tests pass this, with a fake one.
        """
        self.model = model or DEFAULT_MODEL
        self.key = key
        self.timeout = timeout
        self._sdk = sdk

    def complete(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        sdk = self._sdk if self._sdk is not None else _anthropic()
        try:
            client = sdk.Anthropic(api_key=self.key or api_key(), timeout=self.timeout, max_retries=1)
            response = client.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
            )
        except sdk.AuthenticationError as e:
            raise LlmError("Anthropic didn't accept the API key. Check ANTHROPIC_API_KEY or the key in the keyring.") from e
        except sdk.APIConnectionError as e:
            # A timeout is a connection error too.
            raise LlmError("Couldn't reach Anthropic. Check your internet connection.") from e
        except sdk.APIStatusError as e:
            raise LlmError(f"Anthropic answered with an error ({e.status_code}): {_message(e)}") from e
        except Exception as e:  # Like no API key at all, which the SDK raises as a TypeError. Anything else is shown, not lost.
            raise LlmError(f"Couldn't ask Anthropic: {e}") from e
        stop = getattr(response, "stop_reason", None)
        if stop == "refusal":
            raise LlmError("The model declined to answer.")
        if stop == "max_tokens":
            raise LlmError("The model's answer was cut off.")
        text = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
        if not text.strip():
            raise LlmError("The model gave an empty answer.")
        return text

def _anthropic():
    try:
        import anthropic  # pyright: ignore[reportMissingImports]  It's an optional dependency.
    except ImportError as e:
        raise LlmError("The anthropic package isn't installed. Install the translator dependencies, see the README.") from e
    return anthropic

def _message(error: Exception) -> str:
    return str(getattr(error, "message", "") or error)

# Picking senses.

SENSE_SYSTEM = ("You help a translation tool pick the meaning of words. You get one sentence and, for some of its words, "
                "a numbered list of the dictionary senses that word could have. For each of those words, pick the number of the sense "
                "the word has in this sentence, and explain why in one short sentence, citing the words around it. "
                "Pick only from the listed senses.")

SENSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "picks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "word": {"type": "integer", "description": "The word's number, as listed"},
                    "sense": {"type": "integer", "description": "The number of the sense meant"},
                    "explanation": {"type": "string", "description": "One short sentence on why"},
                },
                "required": ["word", "sense", "explanation"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["picks"],
    "additionalProperties": False,
}

def ambiguous_tokens(sentence: AnalyzedSentence) -> list[int]:
    """The indexes of the tokens with more than one candidate sense, which are the only ones worth asking about."""
    return [i for i, token in enumerate(sentence.tokens) if len(token.senses) > 1]

def sense_prompt(sentence: AnalyzedSentence) -> str:
    """The prompt for picking the senses in one sentence. It holds the sentence and its ambiguous words' candidate senses, nothing else.

    Words are numbered by their token's place in the sentence, from 1, and each word's senses from 1, most likely first.
    """
    lines = [f"Sentence: {sentence.text}", "", "Words:"]
    for index in ambiguous_tokens(sentence):
        token = sentence.tokens[index]
        lines.append(f"{index + 1}. {token.text}" + (f" (dictionary form: {token.lemma})" if token.lemma and token.lemma != token.text else ""))
        for number, sense in enumerate(token.senses[:MAX_CANDIDATES], start=1):
            lines.append(f"   {number}. {sense.label()}")
    return "\n".join(lines)

class LlmSensePicker:
    """A Sense Picker that asks an LLM which candidate sense each word has, with a short explanation for each.

    One request per sentence, and only when a word in it has more than one sense: a word with one sense gets it without asking.
    If the request fails, or its answer doesn't parse, every word gets `fallback`'s pick instead, and `last_error` says why.
    A word the answer leaves out, or picks a sense out of range for, gets `fallback`'s pick too, without counting as a failure.
    """

    def __init__(self, client: LlmClient, fallback: SensePicker | None = None):
        self.client = client
        self.fallback: SensePicker = fallback if fallback is not None else TopSensePicker()
        # Why the last pick fell back to `fallback`, or None if it didn't.
        self.last_error: LlmError | None = None

    def pick(self, sentence: AnalyzedSentence) -> list[SensePick | None]:
        self.last_error = None
        fallback = list(self.fallback.pick(sentence))
        if not ambiguous_tokens(sentence):
            return fallback
        try:
            picked = self._ask(sentence)
        except LlmError as e:
            self.last_error = e
            return fallback
        return [picked.get(i, pick) for i, pick in enumerate(fallback)]

    def _ask(self, sentence: AnalyzedSentence) -> dict[int, SensePick]:
        answer = _parse(self.client.complete(SENSE_SYSTEM, sense_prompt(sentence), SENSE_SCHEMA))
        picks = answer.get("picks") if isinstance(answer, dict) else None
        if not isinstance(picks, list):
            raise LlmError("The model's answer wasn't in the expected form.")
        asked = set(ambiguous_tokens(sentence))
        result: dict[int, SensePick] = {}
        for item in picks:
            if not isinstance(item, dict):
                continue
            word, sense = item.get("word"), item.get("sense")
            if not isinstance(word, int) or not isinstance(sense, int) or word - 1 not in asked:
                continue
            senses = sentence.tokens[word - 1].senses[:MAX_CANDIDATES]
            if 1 <= sense <= len(senses):
                result[word - 1] = SensePick(senses[sense - 1], str(item.get("explanation") or "").strip())
        return result

def _parse(text: str) -> Any:
    try:
        return json.loads(text)
    except (TypeError, ValueError) as e:
        raise LlmError("The model's answer wasn't valid JSON.") from e

# Smoothing a back-translation.

SMOOTHING_SYSTEM = ("You help a translation tool for a constructed language. You get one sentence's word-by-word gloss, in Leipzig "
                    "glossing style, and a rough free translation made from it by rules. Rewrite the free translation so it reads naturally, "
                    "keeping its meaning, and the tense, number and person the gloss marks. Don't add anything the gloss doesn't say. "
                    "A ? in the gloss is a word with no meaning yet, so leave it out or keep it as it's written.")

SMOOTHING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"translation": {"type": "string", "description": "The smoothed free translation"}},
    "required": ["translation"],
    "additionalProperties": False,
}

def smoothing_prompt(words: Sequence[GlossedWord], draft: str) -> str:
    """The prompt for smoothing one Sentence's free translation: its gloss line and the draft, nothing else."""
    gloss_line = " ".join(word.gloss for word in words if word.gloss)
    return f"Gloss: {gloss_line}\nRough translation: {draft}"

class LlmRealizer:
    """A Realizer that writes the free translation with another Realizer, then asks an LLM to make it read naturally.

    If the request fails, the other Realizer's translation is kept, and `last_error` says why.
    """

    def __init__(self, client: LlmClient, base: Realizer):
        self.client = client
        self.base = base
        self.last_error: LlmError | None = None

    def realize(self, words: Sequence[GlossedWord], ending: str) -> str:
        self.last_error = None
        draft = self.base.realize(words, ending)
        if not draft.strip():
            return draft
        try:
            answer = _parse(self.client.complete(SMOOTHING_SYSTEM, smoothing_prompt(words, draft), SMOOTHING_SCHEMA))
            smoothed = answer.get("translation") if isinstance(answer, dict) else None
            if not isinstance(smoothed, str) or not smoothed.strip():
                raise LlmError("The model's answer wasn't in the expected form.")
        except LlmError as e:
            self.last_error = e
            return draft
        return smoothed.strip()

# A function that makes the LlmClient to use, so the page can make one per request with the current settings, and tests can pass a fake.
ClientFactory = Callable[[], LlmClient]

__all__ = ["API_KEY_VARIABLE", "DEFAULT_MODEL", "KEYRING_SERVICE", "KEYRING_USER", "MAX_CANDIDATES", "SENSE_SCHEMA", "SENSE_SYSTEM",
           "SMOOTHING_SCHEMA", "SMOOTHING_SYSTEM", "AnthropicClient", "ClientFactory", "LlmClient", "LlmError", "LlmRealizer",
           "LlmSensePicker", "ambiguous_tokens", "api_key", "keyring_available", "save_api_key", "sense_prompt", "smoothing_prompt"]
