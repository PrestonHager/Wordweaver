# The LLM sense picker is an opt-in app setting that sends only the sentence

Spec #27 lets an LLM help with the Translator's hardest step, picking each word's sense, and explain its choices (#280).
That means sending text to an outside service, which a conlanger may not want for an unpublished Language.
The Translator also has to keep working fully offline, as it does without it (ADR 0007, ADR 0008).

## Decision

- **Off by default, and an app setting.** Whether it's on, and the model, are kept in `QSettings` with the theme and the IPA
  shortcuts (`translator/settings.py`, keys `translator/llm` and `translator/llm_model`), never in the Project.
  Opening someone else's Project can't turn it on, and the file format doesn't change.
  The setting lives on the Translator page, in a **Pick senses with an LLM** card, since the app has no preferences window,
  and the card says in plain words that turning it on sends text to Anthropic, what's sent, and that it's an app setting.
- **What's sent is the sentence and its candidate senses, nothing more.** `llm.sense_prompt(sentence)` takes only an `AnalyzedSentence`,
  so it can't reach the Project: the sentence as typed, and for each word with more than one candidate, the word, its lemma, and its
  candidates' labels (lemmas, part of speech, gloss), at most 20, most likely first. Words with one sense aren't sent, and a sentence
  with no ambiguous word isn't sent at all. Smoothing a back-translation sends the one Sentence's gloss line and the built-in free
  translation (`llm.smoothing_prompt`), and only when you click **Smooth with LLM**. `test/test_translator_llm.py` checks the prompts'
  exact contents and that the Project's, Language's and Entries' names and Forms aren't in them.
- **A second SensePicker.** `LlmSensePicker(client, fallback)` asks once a sentence and returns `SensePick(sense, explanation)`s, as
  ADR 0007 planned. It picks only from the listed candidates. A word the answer leaves out, or gives a sense out of range for, keeps
  the fallback's pick. Smoothing is `LlmRealizer(client, base)`, a Realizer wrapping the built-in one.
- **A small client interface.** `LlmClient.complete(system, prompt, schema) -> str` is the whole provider seam. `AnthropicClient` uses the
  official `anthropic` SDK's Messages API, with structured outputs (a JSON Schema) so the answer always parses, and low effort, since this is
  a small job and should be quick. The SDK is imported lazily and is in the `translator` extra, with `keyring`. The default model is
  `claude-sonnet-5-5`. Another provider is another class with `complete`.
- **The API key comes from `ANTHROPIC_API_KEY`, or else the OS keyring** (`keyring` package, service `Wordweaver`), which the page can
  save a key into. It's never in the Project or in plain `QSettings`. With neither, the SDK's own lookup is tried, and fails with a message.
- **Failures fall back to the built-in pipeline, and say so.** Any error, from no network or no key to an answer in the wrong shape, is an
  `LlmError` with a message for the user. The picker then uses `TopSensePicker` for that sentence, and the page stops asking for the rest of
  the text, says why in the status line and on the setting, and translates as if it were off. Smoothing keeps the built-in translation.
- **It never blocks the UI.** The page asks on the same `QThread` that analyzes the text, after analyzing. It keeps the LLM's picks per
  sentence like senses picked by hand, below them, and an `_ExplainedPicker` hands back the LLM's pick, explanation and all, when that's
  still the token's sense. So changing a sense, filling a gap, or coming back to the page re-translates without asking again.
  Smoothing runs on its own thread too.

### Decisions made along the way

- No server-side refusal fallbacks (`fallbacks`): the model is a setting, and that parameter isn't accepted by every model,
  while a refusal already falls back to the built-in picker.
- The explanation shows under the word as *✦ Picked by the LLM: …*, and stays in the sense picker's tooltip as before.
- A sense picked by hand wins over the LLM's. Picking the LLM's sense again drops the hand pick, so its explanation shows again.

## Considered Options

- **A Project setting**: one switch per Language's work, but a shared Project would carry the choice to send text to someone else's computer.
- **Sending the Lexicon too**, so the LLM could prefer senses the Language has words for: better guesses, but that's the Project's content,
  which the spec rules out. A sense with no Definition is a Lexical Gap you can see, which is the point.
- **A preferences window** for this and the other app settings: there isn't one yet, and the setting only matters on this page.
- **Asking per word**: more requests and slower, and each word loses the rest of the sentence's context.
- **Calling the LLM in `translate_analyzed`** on the main thread: simpler, but every re-translation would wait on the network and ask again.

## Consequences

- The Translator still works the same with it off, and nothing is sent: the client isn't even made.
- Tests use a fake `LlmClient`, or a fake `anthropic` module for `AnthropicClient`, so the suite never touches the network.
- A provider other than Anthropic needs a class with `complete`, and a setting to pick it.
