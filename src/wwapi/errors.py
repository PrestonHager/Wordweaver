# wwapi/errors.py

"""The errors the Wordweaver API raises. The MCP server turns each one into a tool result with `isError: true` and the message."""

class WWError(Exception):
    """Something the API couldn't do. Every error the API raises on purpose is one of these subclasses."""

class NotFound(WWError):
    """A name or ID matches nothing. The message lists what it could have been."""

class Ambiguous(WWError):
    """A name matches more than one thing. The message lists them, so one can be named by ID instead."""

class Invalid(WWError):
    """The arguments break one of Wordweaver's rules, like a Form with Phonemes the Phoneme Inventory doesn't have. The message is the model's."""

class Conflict(WWError):
    """The project file changed on disk since it was opened or last saved, like when the app saved it. Reload it, or save with force."""
