# Each OS installs updates with its own library, and only ones signed with our key

The app could tell people a newer version was out (ADR 0012), but they had to download and install it themselves (#349).

## Decision

- **macOS: [Sparkle](https://sparkle-project.org)**, loaded with PyObjC. **Windows: [WinSparkle](https://winsparkle.org)**, called with ctypes.
  **Linux: [AppImageUpdate](https://github.com/AppImageCommunity/AppImageUpdate)**'s command-line tool, bundled in the AppImage.
  Each is behind the same small `Updater` class (`src/updater.py`), with one module for each OS.
- **The app still decides when to check.** `update_check.py` asks GitHub at most once a day, and picks the Release. The libraries' own
  scheduled checks are off, and they're given that Release's own feed. So one setting turns checking off everywhere,
  pre-releases work the same everywhere, and there's still no server of ours.
- **Every update is signed with an Ed25519 key, or it isn't installed.** The public half is in the app. The private half is only in a
  GitHub secret and the maintainer's backup. A checksum from the same Release would only catch a damaged download,
  since whoever could replace the file could replace the checksum too.
  Sparkle and WinSparkle check the signature themselves. AppImageUpdate can't check this kind, so `updater_linux.py` does.
- **Without the key, the app only links to the Release page**, as before. That covers forks, older Releases, running from source, and the Nix package.
- **The startup check now opens a window** when it finds a version it can install, unless you skipped that one. This replaces the part of ADR 0012
  that only showed a button in the status bar. The button is still there, and offers it again.
- **Nothing installs without asking, and the Project is offered for saving first.** With **Install Updates Automatically**, which is off
  until you turn it on, the update downloads by itself and installs when you quit.
  After a download on Linux, the app asks again before it restarts, since you could be in the middle of something.

This doesn't need the Apple and Windows certificates from #350. The update key is separate from them, and free.
Sparkle accepts an app without a Developer ID as long as the update key's signature is good, and the files these libraries download
don't get the "from the internet" mark that sets off Gatekeeper and SmartScreen. Windows still says *Unknown publisher* when it asks for permission.

## Why WinSparkle and not Velopack

- WinSparkle runs the NSIS installer we already have. Velopack replaces the installer with its own, which installs for one user in AppData.
  People who have Wordweaver in Program Files would end up with two copies, or need a migration, and the `.wwproj` file type would have to be redone.
- WinSparkle reads the same kind of feed as Sparkle, signed the same way, so one script makes both.
- Velopack could download only what changed, and update without an administrator. We give those up.

## What to know when changing it

- **Sparkle ignores everything after a dash in a version**, so `0.4.0-beta` and `0.4.0` would be the same to it. The feeds and `CFBundleVersion`
  use `0.4.0beta` (`updater.sparkle_version`).
- WinSparkle calls back on its own threads. Its question whether the app can close is answered on the UI thread, while WinSparkle waits.
- WinSparkle always shows its download window, even for an automatic update.
- The installer needs an administrator, so Windows asks for permission for every update. It gets `/S /UPDATE`, which waits for the app to close.
  Those arguments are in the app, not the feed, since only the installer is signed.
- The signature for Linux covers the version too, so an old AppImage can't be passed off as a new one. The new file keeps the old one's name.
- The Apple silicon and Intel apps are separate downloads, so they have a feed each.
- AppImageUpdate's newest release calls itself an alpha. If it fails, the app says so and links to the Release page.
- **If the private key is lost, no copy people have can update itself again.** They'd have to download one with a new key.

## Other options

- **One updater of our own in Python**, for every OS: the same window everywhere and fewer parts to bundle, but the code that replaces the app
  would be ours to get right.
