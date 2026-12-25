# Releasing Wordweaver

The Build workflow (`.github/workflows/python-app-build.yml`) builds the apps on every push to `dev` and `main`,
and on pull requests that change the packaging (`Wordweaver.spec`, `src/wordweaver.nsi`, `packaging/**`, `src/updater*.py`, `pyproject.toml`, `uv.lock`, `.github/workflows/**`).
Those builds are workflow artifacts only.
A `v*` tag also runs the tests, then makes a draft GitHub Release with the builds, `SHA256SUMS`, and the version's notes from `CHANGELOG.md`.

## Cutting a release

1. Pick the version, `X.Y.Z`, or `X.Y.Z-beta` for a pre-release. The Windows installer puts only the numbers in its file details.
   A pre-release is only offered to people who turned on **Include Pre-releases**. The workflow marks its Release as one.
2. Set it in both `VERSION` and `pyproject.toml`'s `version`, then run `~/.local/bin/uv lock` so `uv.lock` records it.
   The workflow fails if `VERSION`, `pyproject.toml` and the tag disagree.
3. Add a `## [X.Y.Z] - YYYY-MM-DD` section to `CHANGELOG.md`.
   Everything from that heading to the next `## [` heading becomes the Release notes; the workflow fails if there's no section.
   Update the file names in `README.md`'s download list too.
4. Merge to `dev` (and `main`, if you release from there) and wait for the Build workflow to pass on that commit.
   That catches packaging problems, like a missing hidden import, before the tag.
5. Tag the commit and push the tag:
   ```sh
   git tag -a vX.Y.Z -m "Wordweaver X.Y.Z"
   git push origin vX.Y.Z
   ```
6. Wait for the Build workflow on the tag: `version`, `test`, the four `build` jobs, then `release`.
   Once SignPath is set up, approve its two requests, or the Windows build waits for you and then fails.
   Read each build job's summary, which says which builds weren't signed and why.
7. Open the draft on the Releases page. Check every file below is there, download each one, and try it on its OS:
   it should start, open the default Project, and export a Dictionary PDF and a font.
   Those exports load modules and data files on demand, so they're where a build breaks.
   Read the release job's summary too. If it says the app can't install this version by itself, the update key isn't set up (see below).
8. Publish the draft. Only a published, non-pre-release Release is "latest", which the in-app update check and AppImage updates read.
   With **Include Pre-releases** on, the app reads the list of Releases instead.
9. Open the version before it, and update it from **Help → Check for Updates** on each OS. Nothing in the Build workflow does this.
   Try it with unsaved changes too: it should ask, and open the same Project afterwards.

To redo a release, delete the draft and the tag (`git push origin :refs/tags/vX.Y.Z`), fix things, and tag again.

## Release files

| OS | File | Notes |
| --- | --- | --- |
| Windows | `Wordweaver-X.Y.Z-windows-x86_64-setup.exe` | NSIS installer from `src/wordweaver.nsi`: installs to Program Files, adds a Start menu folder and an uninstaller, and links `.wwproj` files to the app. |
| macOS (Apple Silicon) | `Wordweaver-X.Y.Z-macos.dmg` | `Wordweaver.app` and a link to Applications. Built on `macos-latest`, so it's arm64 only. Needs macOS 14 or newer, which PyQt6 needs. |
| macOS (Intel) | `Wordweaver-X.Y.Z-macos-intel.dmg` | The same, built on `macos-26-intel`, so it's x86_64 only. |
| Linux | `Wordweaver-X.Y.Z-linux-x86_64.AppImage` | Built on Ubuntu 22.04, so it runs on distributions with glibc 2.35 or newer. |
| Linux | `Wordweaver-X.Y.Z-linux-x86_64.AppImage.zsync` | For AppImage delta updates. The AppImage embeds `gh-releases-zsync\|PrestonHager\|Wordweaver\|latest\|Wordweaver-*-linux-x86_64.AppImage.zsync`. |
| Windows | `appcast-windows.xml` | What WinSparkle reads to install this version. |
| macOS | `appcast-macos.xml`, `appcast-macos-intel.xml` | What Sparkle reads, for each kind of Mac. |
| Linux | `Wordweaver-X.Y.Z-linux-x86_64.AppImage.sig` | The version, the AppImage's SHA-256, and a signature of both. |
| All | `SHA256SUMS` | `sha256sum --check --ignore-missing SHA256SUMS` checks a download. |
| All | `SHA256SUMS.asc` | GPG signature of `SHA256SUMS`, only when the GPG secrets are set. |

macOS ships a `.dmg` and no longer a `.pkg`: dragging an app to Applications is what Mac users expect,
it needs no administrator password, and signing a `.pkg` would need a second certificate (Developer ID Installer).

The appcasts and the `.sig` are only there when the update key is set up.

There are two disk images and not one universal2 app, because some of the locked wheels (`pyqt6-qt6`, `pillow`) only come for one architecture each.
GitHub has no free `latest` label for Intel, so when it retires `macos-26-intel`, pick a newer one from
[its list of runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), or drop the Intel build if there's none left.

## How the builds are made

- `Wordweaver.spec` is the one PyInstaller spec. Windows gets a one-file `dist/Wordweaver.exe`;
  Linux and macOS get a folder, `dist/Wordweaver/`, which macOS wraps in `dist/Wordweaver.app`.
- `packaging/fetch_updater.py` downloads the library that installs updates on that OS into `build/updater/`, pinned by its SHA-256.
  `Wordweaver.spec` bundles WinSparkle, `build-appimage.sh` adds AppImageUpdate, and `packaging/macos/add-sparkle.sh` adds Sparkle.
  A build without it works, but can't update itself, and fails the self test.
- `packaging/macos/sign-app.sh` signs the app and Sparkle inside it, with a certificate or without one.
- `packaging/make_appcast.py` signs the updates and writes the feeds, in the release job.
- `packaging/linux/build-appimage.sh` wraps `dist/Wordweaver/` in an AppImage with the `.desktop` file, icon, AppStream metadata and `application/x-wordweaver-project` MIME type from `packaging/linux/`.
  It downloads a pinned appimagetool and AppImage runtime and checks their SHA-256 sums; the comment at its top says how to update them.
- `packaging/macos/build-dmg.sh` makes the disk image with `hdiutil`.
- `packaging/smoke_test.py` checks each build: that the modules and data files loaded on demand are in the bundle,
  that `--self-test` exits with 0, and on Linux and macOS that the app keeps running offscreen for 15 seconds.
- `Wordweaver --self-test` (`src/self_test.py`) imports the modules loaded on demand, reads the bundled data files, builds the window
  with the default Project without showing it, exports a font, a Dictionary PDF and a Grammar Sketch PDF to a temporary folder,
  and loads the updater.
  It exits with 0 or 1 and prints what failed. It doesn't touch the user's settings, cache or Projects, or use the network.
  When you add a module that's only imported inside a function, add it to `ON_DEMAND_MODULES` there. The smoke test reads that list too.

You can build the Linux AppImage locally:

```sh
~/.local/bin/uv run python packaging/fetch_updater.py
~/.local/bin/uv run python -m PyInstaller --noconfirm Wordweaver.spec
packaging/linux/build-appimage.sh
~/.local/bin/uv run python packaging/smoke_test.py contents dist/Wordweaver/Wordweaver dist/Wordweaver/_internal
APPIMAGE_EXTRACT_AND_RUN=1 ~/.local/bin/uv run python packaging/smoke_test.py run --gui 15 -- dist/Wordweaver-*-linux-x86_64.AppImage
```

## Opening `.wwproj` files

Double-clicking a Project opens it in Wordweaver. `src/main.py` takes the file as an argument, or from macOS as a `QFileOpenEvent`.

- **Windows**: `src/wordweaver.nsi` registers the `Wordweaver.Project` file type for every user, in a component you can turn off.
  It's always listed under **Open with**, and it's the default unless another program already is.
  The uninstaller removes the file type, and `.wwproj`'s default only if it's still Wordweaver's.
- **macOS**: `Wordweaver.spec` declares the file type in the app's `Info.plist`.
- **Linux**: the `.desktop` file has the MIME type and `%f`. An AppImage isn't installed by itself, so this only works once a tool
  like AppImageLauncher or Gear Lever has added it to the desktop.

Check it by hand when you change it, since the Build workflow never installs the app: double-click a Project, with Wordweaver closed and,
on macOS, open. On Windows, uninstall it afterwards and check that `HKLM\Software\Classes\Wordweaver.Project` is gone.

## Updates from inside the app

[ADR 0014](adr/0014-each-os-installs-updates-with-its-own-library.md) has how this works. It needs a key, which you make once:

```sh
packaging/setup-signing.sh updates
```

That sets the `UPDATE_SIGNING_KEY` secret, and writes the public half to `packaging/update-public-key.txt` for you to commit.
**Back up `~/.wordweaver-signing/update-key.der`.** Without it, no copy of the app that people have can update itself again.

The first version with the public key in it can't be installed from inside an older one. The versions after it can.

## Code signing

Signing is skipped, with a line in the job summary, when its secrets aren't set and on pull requests.
Add the secrets under **Settings → Secrets and variables → Actions** in the GitHub repository. Never commit a certificate or password.

[`packaging/setup-signing.sh`](../packaging/setup-signing.sh) walks you through getting each certificate and sets the secrets.
It runs in Git Bash on Windows, so it doesn't need a Mac:

```sh
packaging/setup-signing.sh macos
packaging/setup-signing.sh windows
```

[ADR 0013](adr/0013-sign-windows-builds-with-signpath.md) has why these were picked.

### macOS: Developer ID and notarization

| Secret | What it is |
| --- | --- |
| `MACOS_CERTIFICATE_P12` | The Developer ID Application certificate and its private key, as a `.p12`, in base64. |
| `MACOS_CERTIFICATE_PASSWORD` | The password of the `.p12`. |
| `MACOS_SIGNING_IDENTITY` | The certificate's name, such as `Developer ID Application: Preston Hager (TEAMID1234)` (`security find-identity -v -p codesigning`). |
| `APPLE_ID` | The Apple Account email of the developer account. |
| `APPLE_TEAM_ID` | The 10-character Team ID from the Apple Developer membership page. |
| `APPLE_APP_PASSWORD` | An app-specific password for that Apple Account, from account.apple.com → Sign-In and Security. |

The certificate comes from a request made with `openssl`, and the script puts it in a `.p12` with Apple's G2 intermediate certificate.
The `.p12` uses 3DES and SHA-1, because macOS's `security import` can't read what OpenSSL 3 makes by default.
Keep a backup of `~/.wordweaver-signing`, which has the private key.

The workflow imports the certificate into a temporary keychain (`packaging/macos/setup-keychain.sh`),
signs `Wordweaver.app` with the hardened runtime and `packaging/macos/entitlements.plist`, checks the signed app still starts,
then signs the `.dmg`, notarizes it with `xcrun notarytool submit --wait`, staples the ticket, and checks it with `spctl`.
The entitlements allow unsigned executable memory (Python's ctypes needs it) and turn off library validation (for the bundled Python extensions and Qt plugins).

### Windows: SignPath Foundation

| Name | Kind | What it is |
| --- | --- | --- |
| `SIGNPATH_API_TOKEN` | Secret | The API token of a SignPath user who's a submitter in the signing policy. |
| `SIGNPATH_ORGANIZATION_ID` | Variable | The SignPath organization's ID. |
| `SIGNPATH_PROJECT` | Variable | The project's slug. |
| `SIGNPATH_POLICY` | Variable | The release signing policy's slug. |

Only version tags and builds started by hand are signed, because **someone has to approve each request on SignPath**.
There are two for each build: `Wordweaver.exe`, before NSIS packs it, then the installer. Each waits up to two hours; if one runs out, rerun the job.
The workflow then checks both with `signtool verify /pa /tw`, which also fails if there's no timestamp.
The uninstaller that NSIS writes on the user's computer isn't signed.

SignPath only signs a file with the right product name and version in it. Those come from `Wordweaver.spec` and `src/wordweaver.nsi`,
and the rules are in `packaging/windows/signpath-app.xml` and `signpath-installer.xml`. SignPath uses its own copy, so paste any change there too.

The unsigned files are uploaded as `unsigned-app` and `unsigned-installer`. The release job only downloads `wordweaver-*`, so they can't get into a Release.

SignPath's rules need a [code signing policy](../docs/source/code_signing_policy.rst), linked from the README and from each Release's notes, which the workflow does.
**Keep its list of what Wordweaver sends over the network right** when you add anything that goes online.
Once SignPath accepts the project and a signed Release is out, update that page, the README and the Installation page, which say the builds aren't signed.

SmartScreen can still warn about a signed app until enough people have downloaded it.
If the warning stays, submit the installer at <https://www.microsoft.com/wdsi>.

### Linux: GPG

| Secret | What it is |
| --- | --- |
| `GPG_SIGNING_KEY` | An ASCII-armored secret key: `gpg --armor --export-secret-keys <key id>`. |
| `GPG_PASSPHRASE` | The key's passphrase. |

Make a signing key just for releases (`gpg --full-generate-key`, an ed25519 or RSA 4096 signing key),
and publish its public key, for example in the repository and on keys.openpgp.org, so users can run:

```sh
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check --ignore-missing SHA256SUMS
```

The release job signs `SHA256SUMS`, which covers the AppImage and every other file, as `SHA256SUMS.asc`.
