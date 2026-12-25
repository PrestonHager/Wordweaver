# update_check.py
#
# The in-app update check (#348, ADR 0012): ask GitHub's Releases API for the latest published release, and say whether it's
# newer than the running version. At most once a day on startup, or whenever you pick Help > Check for Updates.
# The request is a plain GET with a generic User-Agent, so nothing about you or your Projects is sent.
# Installing the update it finds is updater.py's job (#349, ADR 0014).

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Protocol
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PyQt6.QtCore import QObject, QSettings, QThread, pyqtSignal

LATEST_RELEASE_URL = "https://api.github.com/repos/PrestonHager/Wordweaver/releases/latest"
# Newest first, with pre-releases, which only people who opt in are offered.
RELEASES_URL = "https://api.github.com/repos/PrestonHager/Wordweaver/releases?per_page=20"
# Where a newer version's notice links to when the release's own page can't be used.
RELEASES_PAGE = "https://github.com/PrestonHager/Wordweaver/releases/latest"
CHECK_INTERVAL = timedelta(hours=24)
TIMEOUT_SECONDS = 10
# A release's JSON is a few kilobytes, so anything much bigger isn't one.
MAX_RESPONSE_BYTES = 1_000_000

_VERSION = re.compile(r"v?(\d+(?:\.\d+)*)(?:-([0-9A-Za-z]+(?:\.[0-9A-Za-z]+)*))?")

@dataclass(frozen=True)
class Version:
    """A version like 0.2.0 or 0.2.0-beta.2. A pre-release comes before its release, as in Semantic Versioning."""
    numbers: tuple[int, ...]
    pre: str | None = None

    def _key(self):
        # 1.0 and 1.0.0 are the same version, so trailing zeros don't count.
        numbers = list(self.numbers)
        while len(numbers) > 1 and numbers[-1] == 0:
            numbers.pop()
        # Numeric parts of a pre-release compare as numbers and before words, so beta.2 < beta.10 and alpha < beta.
        pre = () if self.pre is None else tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in self.pre.split("."))
        return (tuple(numbers), self.pre is None, pre)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Version) and self._key() == other._key()

    def __hash__(self) -> int:
        return hash(self._key())

    def __lt__(self, other: "Version") -> bool:
        return self._key() < other._key()

    def __le__(self, other: "Version") -> bool:
        return self._key() <= other._key()

    def __gt__(self, other: "Version") -> bool:
        return self._key() > other._key()

    def __ge__(self, other: "Version") -> bool:
        return self._key() >= other._key()

    def __str__(self) -> str:
        text = ".".join(str(number) for number in self.numbers)
        return f"{text}-{self.pre}" if self.pre else text

def parse_version(tag: str) -> Version | None:
    """The version in a tag like v0.1.0 or 0.2.0-beta, or None if it isn't one."""
    match = _VERSION.fullmatch(tag.strip())
    if match is None:
        return None
    return Version(tuple(int(part) for part in match.group(1).split(".")), match.group(2))

@dataclass(frozen=True)
class Release:
    version: Version
    html_url: str
    # The tag as GitHub has it, like v0.2.0, for the links to its files.
    tag: str = ""
    # What's new, as Markdown.
    notes: str = field(default="", compare=False)
    # The names of the files attached to it.
    files: frozenset[str] = field(default=frozenset(), compare=False)

def latest_release(payload: object, pre_releases: bool = False) -> Release | None:
    """The newest release in GitHub's answer, or None if there isn't one.

    The answer is one release, or a list of them from RELEASES_URL. Drafts never count, and pre-releases only do with `pre_releases`.
    """
    if isinstance(payload, list):
        found = [release for release in (latest_release(item, pre_releases) for item in payload if isinstance(item, dict)) if release is not None]
        return max(found, key=lambda release: release.version, default=None)
    if not isinstance(payload, dict) or payload.get("draft") or (payload.get("prerelease") and not pre_releases):
        return None
    tag = payload.get("tag_name")
    version = parse_version(tag) if isinstance(tag, str) else None
    # A version like 0.4.0-beta counts as a pre-release even if nobody marked it as one on GitHub.
    if version is None or (version.pre and not pre_releases):
        return None
    url = payload.get("html_url")
    # The link is opened in your browser, so only a page on the project's GitHub is trusted.
    if not isinstance(url, str) or not url.startswith("https://github.com/PrestonHager/Wordweaver/"):
        url = RELEASES_PAGE
    notes = payload.get("body")
    assets = payload.get("assets")
    names = [asset.get("name") for asset in assets if isinstance(asset, dict)] if isinstance(assets, list) else []
    return Release(version, url, str(tag).strip(), notes if isinstance(notes, str) else "",
                   frozenset(name for name in names if isinstance(name, str)))

@dataclass(frozen=True)
class UpToDate:
    current: str

@dataclass(frozen=True)
class UpdateAvailable:
    version: str
    html_url: str
    # The rest is for installing it. See Release.
    tag: str = field(default="", compare=False)
    notes: str = field(default="", compare=False)
    files: frozenset[str] = field(default=frozenset(), compare=False)

@dataclass(frozen=True)
class CheckFailed:
    reason: str

UpdateResult = UpToDate | UpdateAvailable | CheckFailed

class UpdateCheckError(Exception):
    """Asking for the latest release didn't work. The message says why, for the user."""

class ReleaseSource(Protocol):
    def latest(self, pre_releases: bool = False) -> object:
        """The latest release as GitHub's JSON, or with `pre_releases`, a list of the newest ones.
        Blocks, so it's called off the UI thread. Raises UpdateCheckError when it fails."""
        ...

class GitHubReleases:
    """Asks GitHub's Releases API. The request carries only the URL, an Accept header and a User-Agent naming the app's version."""

    def __init__(self, version: str):
        self.version = version

    def latest(self, pre_releases: bool = False) -> object:
        request = Request(RELEASES_URL if pre_releases else LATEST_RELEASE_URL, headers={"Accept": "application/vnd.github+json", "User-Agent": f"Wordweaver/{self.version}"})
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS, context=ssl_context()) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            if error.code == 404:
                raise UpdateCheckError("No release has been published on GitHub yet.") from error
            if error.code in (403, 429):
                raise UpdateCheckError("GitHub is limiting requests right now. Try again later.") from error
            raise UpdateCheckError(f"GitHub answered with an error ({error.code}).") from error
        except (OSError, ValueError) as error:
            raise UpdateCheckError("GitHub couldn't be reached. Check your internet connection.") from error
        if len(body) > MAX_RESPONSE_BYTES:
            raise UpdateCheckError("GitHub's answer wasn't a release.")
        try:
            return json.loads(body)
        except ValueError as error:
            raise UpdateCheckError("GitHub's answer wasn't a release.") from error

def ssl_context():
    # Packaged builds may not find the OS's certificates, so certifi's are used when it's installed.
    try:
        import certifi
    except ImportError:
        return None
    import ssl
    return ssl.create_default_context(cafile=certifi.where())

def check(source: ReleaseSource, current: str, pre_releases: bool = False) -> UpdateResult:
    """Ask `source` for the latest release and compare it with `current`, the running version. Never raises."""
    running = parse_version(current)
    if running is None:
        return CheckFailed(f"This build's version, {current}, isn't one that can be compared.")
    try:
        payload = source.latest(pre_releases)
    except UpdateCheckError as error:
        return CheckFailed(str(error))
    except Exception:
        return CheckFailed("Something went wrong asking GitHub for the latest release.")
    release = latest_release(payload, pre_releases)
    if release is None:
        return CheckFailed("GitHub's answer wasn't a published release.")
    if release.version > running:
        return UpdateAvailable(str(release.version), release.html_url, release.tag, release.notes, release.files)
    return UpToDate(current)

def check_due(last_checked: datetime | None, now: datetime) -> bool:
    """Whether the startup check should ask again: never asked, a day has passed, or the clock went back past the last check."""
    if last_checked is None:
        return True
    return now - last_checked >= CHECK_INTERVAL or last_checked > now

class UpdateSettings:
    """The update check's app preferences, kept with the theme and the Translator's, never in a Project. On until you turn it off."""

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
    def enabled(self) -> bool:
        """Whether the app checks for a newer version on startup."""
        return self._switch("updates/check", True)

    @enabled.setter
    def enabled(self, on: bool):
        self.settings.setValue("updates/check", bool(on))

    def _switch(self, key: str, default: bool) -> bool:
        value = self.settings.value(key, default)
        # QSettings gives back strings from some formats, like ini files.
        return value is True or str(value).lower() == "true"

    @property
    def install(self) -> bool:
        """Whether a newer version downloads by itself and installs when you quit. Off until you turn it on."""
        return self._switch("updates/install", False)

    @install.setter
    def install(self, on: bool):
        self.settings.setValue("updates/install", bool(on))

    @property
    def pre_releases(self) -> bool:
        """Whether pre-releases count as newer versions. Off until you turn it on."""
        return self._switch("updates/pre_releases", False)

    @pre_releases.setter
    def pre_releases(self, on: bool):
        self.settings.setValue("updates/pre_releases", bool(on))

    @property
    def skipped(self) -> str:
        """The version you picked Skip This Version for, or "". The startup check doesn't mention it again."""
        return str(self.settings.value("updates/skipped", "") or "")

    @skipped.setter
    def skipped(self, version: str):
        self.settings.setValue("updates/skipped", version)

    @property
    def last_checked(self) -> datetime | None:
        """When the app last asked GitHub, in UTC, or None if it never has."""
        value = self.settings.value("updates/last_checked")
        if not value:
            return None
        try:
            when = datetime.fromisoformat(str(value))
        except ValueError:
            return None
        return when if when.tzinfo is not None else when.replace(tzinfo=timezone.utc)

    @last_checked.setter
    def last_checked(self, when: datetime):
        self.settings.setValue("updates/last_checked", when.astimezone(timezone.utc).isoformat())

# There's one set of update preferences for the whole app.
update_settings = UpdateSettings()

class _CheckThread(QThread):
    done = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, source: ReleaseSource, current: str, pre_releases: bool, parent: QObject | None = None):
        super().__init__(parent)
        self.source = source
        self.current = current
        self.pre_releases = pre_releases

    def run(self):
        self.done.emit(check(self.source, self.current, self.pre_releases))

class UpdateChecker(QObject):
    """Runs a check on its own thread, so a slow network never freezes the window, and hands the result back on the UI thread."""

    finished = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self._thread: _CheckThread | None = None

    def running(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    def start(self, source: ReleaseSource, current: str, pre_releases: bool = False) -> bool:
        """Start a check, unless one is already running. Returns whether it started."""
        if self.running():
            return False
        self._thread = _CheckThread(source, current, pre_releases, self)
        self._thread.done.connect(self.finished.emit)
        self._thread.start()
        return True

    def wait(self):
        """Wait for a running check to finish, like when the window closes.
        There's no time limit: the request's timeout doesn't cover looking up GitHub's address, and Qt aborts the app
        if a QThread is destroyed while it's still running."""
        if self._thread is not None:
            self._thread.wait()

__all__ = ["CHECK_INTERVAL", "LATEST_RELEASE_URL", "RELEASES_PAGE", "RELEASES_URL", "CheckFailed", "GitHubReleases", "Release", "ReleaseSource",
           "UpdateAvailable", "UpdateCheckError", "UpdateChecker", "UpdateResult", "UpdateSettings", "UpToDate", "Version", "check",
           "check_due", "latest_release", "parse_version", "ssl_context",
           "update_settings"]
