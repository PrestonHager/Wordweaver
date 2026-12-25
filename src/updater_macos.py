# updater_macos.py
#
# Updates on macOS, with Sparkle (ADR 0014). It has its own windows for the offer, the release notes and the download, checks the
# disk image's signature against SUPublicEDKey in Info.plist, swaps the app and opens it again.
# It quits the app the way Cmd+Q does, so App.closeEvent asks about unsaved changes, and saying Cancel there stops the update.
#
# Sparkle is an Objective-C framework in the app bundle, loaded with PyObjC.

import logging
from collections.abc import Callable
from pathlib import Path

import objc  # pyright: ignore[reportMissingImports]  Only installed on macOS.
from PyQt6.QtCore import QObject

from update_check import UpdateAvailable, update_settings
from updater import Updater

# SPUUserUpdateChoice's first value.
CHOICE_SKIP = 0

logger = logging.getLogger(__name__)

def framework_path() -> Path:
    """Sparkle.framework in the running app, which packaging/macos/add-sparkle.sh puts there."""
    bundle = objc.lookUpClass("NSBundle").mainBundle()
    return Path(str(bundle.bundlePath())) / "Contents" / "Frameworks" / "Sparkle.framework"

def load_controller(delegate, start: bool):
    """Load Sparkle and make its controller. With `start`, it tells the user if the app isn't set up for updates."""
    objc.loadBundle("Sparkle", {}, bundle_path=str(framework_path()))
    controller = objc.lookUpClass("SPUStandardUpdaterController")
    return controller.alloc().initWithStartingUpdater_updaterDelegate_userDriverDelegate_(start, delegate, None)

class WordweaverUpdaterDelegate(objc.lookUpClass("NSObject")):
    """What Sparkle asks and tells the app. The names and signatures are SPUUpdaterDelegate's."""

    owner: "SparkleUpdater"

    def feedURLStringForUpdater_(self, updater):
        return self.owner.feed

    @objc.typedSelector(b"v@:@q@@")
    def updater_userDidMakeChoice_forUpdate_state_(self, updater, choice, item, state):
        # Sparkle's window has a checkbox for installing automatically, which it has saved by now.
        automatic = bool(updater.automaticallyDownloadsUpdates())
        if automatic != update_settings.install:
            self.owner.install_changed.emit(automatic)
        if choice == CHOICE_SKIP:
            self.owner.skipped.emit(str(item.displayVersionString()))

    @objc.typedSelector(b"Z@:@@@?")
    def updater_willInstallUpdateOnQuit_immediateInstallationBlock_(self, updater, item, install_now):
        self.owner.waiting.emit(str(item.displayVersionString()))
        # No, the app won't call `install_now` itself: quitting installs it.
        return False

    def updater_didAbortWithError_(self, updater, error):
        # Sparkle has shown it already, if the user asked for the update.
        logger.warning(f"Sparkle stopped: {error.localizedDescription()}")

class SparkleUpdater(Updater):
    def __init__(self, can_quit: Callable[[], bool], parent: QObject | None = None):
        super().__init__(can_quit, parent)
        self.feed: str | None = None
        # Sparkle only keeps a weak reference to its delegate, so this one has to last.
        self._delegate = WordweaverUpdaterDelegate.alloc().init()
        self._delegate.owner = self
        self._controller = load_controller(self._delegate, start=True)

    def feed_name(self, version: str) -> str:
        import platform
        # The two builds are separate downloads, so they have separate feeds. See packaging/macos/build-dmg.sh.
        return "appcast-macos.xml" if platform.machine() == "arm64" else "appcast-macos-intel.xml"

    def offer(self, update: UpdateAvailable, asked: bool, automatic: bool):
        self.feed = self.feed_url(update)
        updater = self._controller.updater()
        # The setting itself and not `automatic`, since Sparkle shows it as a checkbox. It still asks when the user asked for the update.
        updater.setAutomaticallyDownloadsUpdates_(update_settings.install)
        if asked:
            self._controller.checkForUpdates_(None)
        elif not updater.sessionInProgress():
            updater.checkForUpdatesInBackground()

__all__ = ["SparkleUpdater", "framework_path", "load_controller"]
