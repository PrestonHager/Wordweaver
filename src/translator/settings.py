# translator/settings.py
#
# The Translator's app preferences (#280, ADR 0010): whether the LLM sense picker is on, and which model it uses.
# They're kept with the app's other settings, like the theme and the IPA shortcuts, never in the Project, since sending text
# to an outside service is your choice on this computer, not something a Project you open should turn on.
# The API key isn't kept here either: it comes from the environment or the OS keyring (see translator/llm.py).

from PyQt6.QtCore import QSettings

from translator.llm import DEFAULT_MODEL, AnthropicClient, LlmClient

class TranslatorSettings:
    """The Translator's app preferences. The LLM is off until you turn it on."""

    def __init__(self, settings: QSettings | None = None):
        self._settings = settings

    @property
    def settings(self) -> QSettings:
        # Made the first time it's needed, so tests can swap in their own with `use` first.
        if self._settings is None:
            self._settings = QSettings("Wordweaver", "Wordweaver")
        return self._settings

    def use(self, settings: QSettings):
        self._settings = settings

    @property
    def llm_enabled(self) -> bool:
        """Whether the Translator asks an LLM to pick senses, which sends the sentence and its candidate senses to Anthropic."""
        value = self.settings.value("translator/llm", False)
        # QSettings gives back strings from some formats, like ini files.
        return value is True or str(value).lower() == "true"

    @llm_enabled.setter
    def llm_enabled(self, on: bool):
        self.settings.setValue("translator/llm", bool(on))

    @property
    def llm_model(self) -> str:
        """The model's ID, like claude-sonnet-5-5."""
        return str(self.settings.value("translator/llm_model", DEFAULT_MODEL) or DEFAULT_MODEL).strip() or DEFAULT_MODEL

    @llm_model.setter
    def llm_model(self, model: str):
        model = model.strip()
        if model and model != DEFAULT_MODEL:
            self.settings.setValue("translator/llm_model", model)
        else:
            self.settings.remove("translator/llm_model")

    def make_client(self) -> LlmClient:
        """The client for the model picked now. It finds the API key when it's asked, so a key set later is picked up."""
        return AnthropicClient(self.llm_model)

# There's one set of Translator preferences for the whole app.
translator_settings = TranslatorSettings()

__all__ = ["TranslatorSettings", "translator_settings"]
