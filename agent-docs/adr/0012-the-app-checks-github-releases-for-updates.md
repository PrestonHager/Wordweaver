# The app checks GitHub Releases for updates, once a day, and you can turn it off

Ticket #348 makes Wordweaver something people download and run without Python, so most users won't watch the repository.
Nothing in the app told them a newer version was out. The check has to be cheap, honest about the request it makes,
and never send anything about the user's Projects, which may be unpublished conlangs.

## Decision

- **Ask GitHub's Releases API, not our own server.** The builds are published as GitHub Releases (#348's release workflow), so
  `GET https://api.github.com/repos/PrestonHager/Wordweaver/releases/latest` is already the source of truth for what's out.
  There's no server for us to run, pay for, or keep secure, and no log of our own of who asked. That endpoint only returns
  the latest published release, never a draft or a pre-release, and `update_check.latest_release` skips those too, in case it ever does.
- **What's sent is a plain GET, nothing more.** The request has the URL, `Accept: application/vnd.github+json`, and a generic
  `User-Agent: Wordweaver/<version>` (GitHub's API rejects requests without one). No query string, no body, no cookies, no token,
  and no Project, Language, file name or machine identifier. `GitHubReleases.latest` is the only code that makes the request, and
  `test/test_update_check.py` checks its exact URL, method and headers. GitHub sees the IP address, as with any web request,
  and the version string.
- **At most once a day, on startup.** `main()` calls `App.check_for_updates_on_startup()` after showing the window. It checks only when
  `check_due(last_checked, now)` says a day (`CHECK_INTERVAL`, 24 hours) has passed, or the clock went back past the last check.
  The time is saved when a check starts, so a failed check waits a day too, and an offline user isn't asked again on every launch.
  The window itself never checks, so tests that build `App` never reach the network; they swap `App.release_source` for a fake.
- **Quiet on startup, and always answers when asked.** A newer version shows a permanent **Wordweaver X is available** button in
  the status bar's right corner, which opens the release's page. In a build that can install updates, it offers to install the new version instead ([ADR 0014](0014-each-os-installs-updates-with-its-own-library.md)). Up to date or failed, the startup check shows nothing and only logs.
  **Help → Check for Updates** checks now and always says what it found: the newer version, "You're on the latest version", or why it failed.
- **On by default, opt-out.** **Help → Check for Updates Automatically** is a checkable menu item kept in `QSettings` with the theme and
  the Translator's settings (`UpdateSettings`, keys `updates/check` and `updates/last_checked`, and ADR 0014's `updates/install`, `updates/pre_releases` and `updates/skipped`), never in the Project, since whether
  the app goes online is a choice on this computer. It's on by default because a once-a-day request with nothing personal in it is a
  fair trade for knowing about fixes, unlike the Translator's LLM (ADR 0010), which sends your text and is off by default.
- **Off the UI thread.** `UpdateChecker` runs `check(source, version)` on a `QThread` and hands the result back as a queued signal.
  The request has a 10 second timeout, and the window waits for a running check when it closes, like the Translator's thread.
  It uses `urllib` rather than `QNetworkAccessManager`, since Python's `ssl` module is always bundled by PyInstaller while Qt's
  TLS backend plugin may not be, and certifi's certificates are used when it's installed.
- **A newer version is a higher version.** Tags are parsed as `v0.1.0` or `0.2.0-beta.2`. A pre-release sorts before its release, numeric
  pre-release parts compare as numbers, and trailing zeros don't count. A link off `https://github.com/PrestonHager/Wordweaver/` is
  replaced with the releases page, since it's opened in the browser.

## Not decided here

- **Installing updates from inside the app is [ADR 0014](0014-each-os-installs-updates-with-its-own-library.md).** It builds on this check.
  It also added **Include Pre-releases**, which asks for `/releases?per_page=20` instead, since `releases/latest` never has one.
- Signing the builds is #350.
