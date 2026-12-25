import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

# Run Qt without a screen, so this works in CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from PyQt6.QtCore import QCoreApplication, QSettings
from PyQt6.QtWidgets import QApplication, QMessageBox

from main import App
from theme import theme
from update_check import (CHECK_INTERVAL, LATEST_RELEASE_URL, RELEASES_PAGE, RELEASES_URL, CheckFailed, GitHubReleases, UpdateAvailable,
                          UpdateCheckError, UpdateSettings, UpToDate, Version, check, check_due, latest_release, parse_version,
                          update_settings)
from wordweaver_project import Project

app = QApplication.instance() or QApplication([])

def release(tag: str, url: str = "https://github.com/PrestonHager/Wordweaver/releases/tag/v9", **extra) -> dict:
    return {"tag_name": tag, "html_url": url, "draft": False, "prerelease": False, **extra}

def v(tag: str) -> Version:
    version = parse_version(tag)
    assert version is not None, tag
    return version

class FakeSource:
    """A ReleaseSource that hands back a payload, or raises, without touching the network."""

    def __init__(self, payload: object = None, error: Exception | None = None):
        self.payload = payload
        self.error = error
        self.calls = 0

    def latest(self, pre_releases: bool = False) -> object:
        self.calls += 1
        self.pre_releases = pre_releases
        if self.error is not None:
            raise self.error
        return self.payload

class TestVersions(unittest.TestCase):
    def test_parses_tags_with_and_without_v(self):
        self.assertEqual(parse_version("v0.1.0"), parse_version("0.1.0"))
        self.assertEqual(str(parse_version("v0.1.0")), "0.1.0")
        self.assertEqual(str(parse_version("0.2.0-beta")), "0.2.0-beta")

    def test_rejects_tags_that_arent_versions(self):
        for tag in ("", "latest", "v", "1..2", "v1.x", "1.0-"):
            with self.subTest(tag=tag):
                self.assertIsNone(parse_version(tag))

    def test_orders_versions_numerically(self):
        self.assertLess(v("0.9.0"), v("0.10.0"))
        self.assertLess(v("0.1.0"), v("0.1.1"))
        self.assertLess(v("1.0"), v("1.0.1"))
        self.assertEqual(v("1.0"), v("1.0.0"))

    def test_a_pre_release_comes_before_its_release(self):
        self.assertLess(v("0.2.0-beta"), v("0.2.0"))
        self.assertLess(v("0.1.0"), v("0.2.0-beta"))
        self.assertLess(v("0.2.0-beta"), v("0.2.0-beta.2"))
        self.assertLess(v("0.2.0-beta.2"), v("0.2.0-beta.10"))
        self.assertLess(v("0.2.0-alpha"), v("0.2.0-beta"))

class TestLatestRelease(unittest.TestCase):
    def test_reads_the_tag_and_link(self):
        found = latest_release(release("v0.2.0", "https://github.com/PrestonHager/Wordweaver/releases/tag/v0.2.0"))
        assert found is not None
        self.assertEqual(str(found.version), "0.2.0")
        self.assertEqual(found.html_url, "https://github.com/PrestonHager/Wordweaver/releases/tag/v0.2.0")

    def test_skips_drafts_and_pre_releases(self):
        self.assertIsNone(latest_release(release("v0.2.0", draft=True)))
        self.assertIsNone(latest_release(release("v0.2.0", prerelease=True)))
        # Someone forgot to mark this one on GitHub.
        self.assertIsNone(latest_release(release("v0.2.0-beta")))

    def test_skips_payloads_in_the_wrong_shape(self):
        for payload in (None, [], "v0.2.0", {}, {"tag_name": 2}, {"tag_name": "nightly", "html_url": RELEASES_PAGE}):
            with self.subTest(payload=payload):
                self.assertIsNone(latest_release(payload))

    def test_a_link_off_github_falls_back_to_the_releases_page(self):
        found = latest_release(release("v0.2.0", "https://example.com/evil"))
        assert found is not None
        self.assertEqual(found.html_url, RELEASES_PAGE)

    def test_reads_what_installing_it_needs(self):
        found = latest_release(release("v0.2.0", body="**New**", assets=[{"name": "SHA256SUMS"}, {"name": 3}, "x", {"name": "appcast-windows.xml"}]))
        assert found is not None
        self.assertEqual((found.tag, found.notes, found.files), ("v0.2.0", "**New**", {"SHA256SUMS", "appcast-windows.xml"}))

    def test_pre_releases_are_only_for_people_who_opt_in(self):
        # GitHub lists the newest first by date, so a fix to an old version can come before a newer version.
        releases = [release("v0.3.1"), release("v0.4.0-beta.2", prerelease=True), release("v0.4.0-beta.10", prerelease=True),
                    release("v0.5.0", draft=True), "junk", release("v0.3.0")]
        for pre_releases, expected in ((False, "0.3.1"), (True, "0.4.0-beta.10")):
            with self.subTest(pre_releases=pre_releases):
                found = latest_release(releases, pre_releases)
                assert found is not None
                self.assertEqual(str(found.version), expected)
        self.assertIsNone(latest_release([], True))

class TestCheck(unittest.TestCase):
    def test_a_newer_release_is_an_update(self):
        url = "https://github.com/PrestonHager/Wordweaver/releases/tag/v0.2.0"
        self.assertEqual(check(FakeSource(release("v0.2.0", url)), "0.1.0"), UpdateAvailable("0.2.0", url))

    def test_the_same_or_an_older_release_is_up_to_date(self):
        self.assertEqual(check(FakeSource(release("v0.1.0")), "0.1.0"), UpToDate("0.1.0"))
        self.assertEqual(check(FakeSource(release("v0.0.9")), "0.1.0"), UpToDate("0.1.0"))

    def test_a_release_is_newer_than_its_own_pre_release(self):
        self.assertIsInstance(check(FakeSource(release("v0.2.0")), "0.2.0-beta"), UpdateAvailable)

    def test_failures_say_why(self):
        result = check(FakeSource(error=UpdateCheckError("GitHub couldn't be reached.")), "0.1.0")
        self.assertEqual(result, CheckFailed("GitHub couldn't be reached."))
        self.assertIsInstance(check(FakeSource({"nope": True}), "0.1.0"), CheckFailed)
        self.assertIsInstance(check(FakeSource(release("v0.2.0")), "not a version"), CheckFailed)

    def test_any_error_from_a_source_is_a_failure(self):
        self.assertIsInstance(check(FakeSource(error=OSError("boom")), "0.1.0"), CheckFailed)
        self.assertIsInstance(check(FakeSource(error=ValueError("bad json")), "0.1.0"), CheckFailed)

class TestCheckDue(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)

    def test_due_when_never_checked(self):
        self.assertTrue(check_due(None, self.now))

    def test_at_most_once_a_day(self):
        self.assertEqual(CHECK_INTERVAL, timedelta(hours=24))
        self.assertFalse(check_due(self.now - timedelta(hours=23, minutes=59), self.now))
        self.assertTrue(check_due(self.now - timedelta(hours=24), self.now))
        self.assertTrue(check_due(self.now - timedelta(days=3), self.now))

    def test_due_when_the_last_check_is_in_the_future(self):
        # The clock was set back, so waiting for it would skip checks for days.
        self.assertTrue(check_due(self.now + timedelta(days=2), self.now))

class TestGitHubReleases(unittest.TestCase):
    def test_sends_only_a_plain_get(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"tag_name": "v0.2.0"}'
        with mock.patch("update_check.urlopen", return_value=response) as urlopen:
            self.assertEqual(GitHubReleases("0.1.0").latest(), {"tag_name": "v0.2.0"})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, LATEST_RELEASE_URL)
        self.assertEqual(request.full_url, "https://api.github.com/repos/PrestonHager/Wordweaver/releases/latest")
        self.assertEqual(request.get_method(), "GET")
        self.assertIsNone(request.data)
        self.assertEqual({name.lower(): value for name, value in request.header_items()},
                         {"accept": "application/vnd.github+json", "user-agent": "Wordweaver/0.1.0"})
        self.assertLessEqual(urlopen.call_args.kwargs["timeout"], 15)

    def test_pre_releases_need_the_list_of_releases(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b"[]"
        with mock.patch("update_check.urlopen", return_value=response) as urlopen:
            self.assertEqual(GitHubReleases("0.1.0").latest(True), [])
        self.assertEqual(urlopen.call_args.args[0].full_url, RELEASES_URL)
        self.assertEqual(RELEASES_URL, "https://api.github.com/repos/PrestonHager/Wordweaver/releases?per_page=20")

    def test_network_errors_become_update_check_errors(self):
        with mock.patch("update_check.urlopen", side_effect=OSError("no network")):
            with self.assertRaises(UpdateCheckError):
                GitHubReleases("0.1.0").latest()

class TestUpdateSettings(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.settings = UpdateSettings(QSettings(os.path.join(self.temp_dir.name, "settings.ini"), QSettings.Format.IniFormat))

    def test_on_by_default_and_never_checked(self):
        self.assertTrue(self.settings.enabled)
        self.assertIsNone(self.settings.last_checked)

    def test_keeps_the_switch_and_the_last_check(self):
        self.settings.enabled = False
        when = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
        self.settings.last_checked = when
        self.settings.settings.sync()
        again = UpdateSettings(QSettings(os.path.join(self.temp_dir.name, "settings.ini"), QSettings.Format.IniFormat))
        self.assertFalse(again.enabled)
        self.assertEqual(again.last_checked, when)

    def test_installing_and_pre_releases_are_off_until_turned_on(self):
        self.assertFalse(self.settings.install)
        self.assertFalse(self.settings.pre_releases)
        self.assertEqual(self.settings.skipped, "")
        self.settings.install = self.settings.pre_releases = True
        self.settings.skipped = "0.4.0"
        self.settings.settings.sync()
        again = UpdateSettings(QSettings(os.path.join(self.temp_dir.name, "settings.ini"), QSettings.Format.IniFormat))
        self.assertTrue(again.install)
        self.assertTrue(again.pre_releases)
        self.assertEqual(again.skipped, "0.4.0")

    def test_a_garbled_last_check_is_never(self):
        self.settings.settings.setValue("updates/last_checked", "yesterday-ish")
        self.assertIsNone(self.settings.last_checked)

class TestUpdateUi(unittest.TestCase):
    def setUp(self):
        theme.mode = "light"
        theme.apply(app)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        update_settings.use(QSettings(os.path.join(self.temp_dir.name, "settings.ini"), QSettings.Format.IniFormat))
        self.window = App(Project("Test Project"))

    def tearDown(self):
        self.window.project = None
        self.window.deleteLater()

    def finish(self):
        # The check runs on a thread, and its result comes back as a queued signal.
        self.window.update_checker.wait()
        QCoreApplication.processEvents()

    def test_building_the_window_doesnt_check(self):
        source = FakeSource(release("v99.0.0"))
        self.window.release_source = source
        QCoreApplication.processEvents()
        self.assertEqual(source.calls, 0)
        self.assertTrue(self.window.update_notice.isHidden())

    def test_the_help_menu_has_the_update_items(self):
        titles = [action.text() for action in self.window.menuBar().actions()]
        self.assertIn("&Help", titles)
        self.assertEqual(self.window.menu_actions["check_updates"].text(), "Check for &Updates")
        automatic = self.window.menu_actions["auto_updates"]
        self.assertEqual(automatic.text(), "Check for Updates &Automatically")
        self.assertTrue(automatic.isCheckable())
        self.assertTrue(automatic.isChecked())
        self.assertEqual(self.window.menu_actions["about"].shortcut().toString(), "F1")

    def test_the_toggle_saves_the_setting(self):
        self.window.menu_actions["auto_updates"].trigger()
        self.assertFalse(update_settings.enabled)
        self.window.menu_actions["auto_updates"].trigger()
        self.assertTrue(update_settings.enabled)

    def test_startup_check_shows_a_newer_version(self):
        url = "https://github.com/PrestonHager/Wordweaver/releases/tag/v99.0.0"
        self.window.release_source = FakeSource(release("v99.0.0", url))
        self.window.check_for_updates_on_startup()
        self.finish()
        self.assertFalse(self.window.update_notice.isHidden())
        self.assertIn("99.0.0", self.window.update_notice.text())
        self.assertIsNotNone(update_settings.last_checked)
        with mock.patch("main.web_open") as web_open:
            self.window.update_notice.click()
        web_open.assert_called_once_with(url)

    def test_startup_check_stays_quiet_on_failure_and_when_up_to_date(self):
        for source in (FakeSource(error=UpdateCheckError("offline")), FakeSource(release("v0.0.1"))):
            update_settings.settings.remove("updates/last_checked")
            self.window.release_source = source
            with mock.patch.object(QMessageBox, "exec") as shown:
                self.window.check_for_updates_on_startup()
                self.finish()
            shown.assert_not_called()
            self.assertTrue(self.window.update_notice.isHidden())

    def test_startup_check_skips_when_off_or_not_due(self):
        source = FakeSource(release("v99.0.0"))
        self.window.release_source = source
        update_settings.enabled = False
        self.window.check_for_updates_on_startup()
        update_settings.enabled = True
        update_settings.last_checked = datetime.now(timezone.utc) - timedelta(hours=1)
        self.window.check_for_updates_on_startup()
        self.finish()
        self.assertEqual(source.calls, 0)

    def test_check_now_always_reports(self):
        for source, expected in ((FakeSource(release("v0.0.1")), "You're on the latest version"),
                                 (FakeSource(error=UpdateCheckError("GitHub couldn't be reached.")), "GitHub couldn't be reached."),
                                 (FakeSource(release("v99.0.0")), "99.0.0")):
            with self.subTest(expected=expected):
                self.window.release_source = source
                with mock.patch("main.QMessageBox") as box:
                    self.window.menu_actions["check_updates"].trigger()
                    self.finish()
                shown = box.return_value
                shown.exec.assert_called_once()
                self.assertIn(expected, shown.setText.call_args.args[0])

if __name__ == "__main__":
    unittest.main()
