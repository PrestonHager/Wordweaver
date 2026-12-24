# Windows builds are signed by SignPath Foundation, and macOS builds with a Developer ID

Unsigned builds make Windows SmartScreen and macOS Gatekeeper warn people about Wordweaver, or stop them from opening it (#350).
Only certificates from Apple and from a company Windows trusts fix that, and each costs money or gives something up.

## Decision

- **macOS: Apple's Developer ID and notarization.** There's no other way to pass Gatekeeper outside the App Store. It costs 99 USD a year.
- **Windows: SignPath Foundation**, which signs open-source projects for free. It keeps the key, and only signs files that a GitHub Actions
  run built from this repository.
- **Only releases are signed on Windows.** Every signature needs someone to approve it by hand, so the workflow asks for one on version tags
  and on builds started by hand, not on each push. A release needs two: `Wordweaver.exe`, then the installer that has it inside,
  since SignPath can't open an NSIS installer to sign what's in it.
- **No signing without the secrets.** Forks, pull requests and a repository without them still build, unsigned, and the job summary says so.

## What it costs us

- The publisher Windows shows is SignPath Foundation, not the maintainer.
- SignPath has to accept the project first. Its terms ask for "a certain verifiable reputation", and it can say no, or stop later.
  Until it accepts Wordweaver, the Windows builds stay unsigned.
- Its rules apply to the project: a code signing policy on the home and download pages (`docs/source/code_signing_policy.rst`),
  two-factor authentication, only open-source parts, and the right product name and version in each signed file.

## What signing doesn't do

It doesn't end the SmartScreen warning on day one. Microsoft says no certificate does any more, including EV ones since 2024:
an app earns a reputation from its downloads.

## Other options

- **Azure Artifact Signing**: about 10 USD a month, with the maintainer's own verified name as the publisher and no approval by hand.
  Individuals have to be in the USA or Canada. It's the one to use if SignPath turns Wordweaver down.
- **OV certificate**: 150 to 300 USD a year, with its key on a hardware token or the seller's cloud, and the same SmartScreen warnings.
- **EV certificate**: 400 USD a year or more, and it no longer skips the warnings either.
- **Microsoft Store**: the only way to have no warning from the start. The Store signs MSIX packages itself, and an account is free.
  It would be a second download next to the installer, not a replacement.

## Sources

[SignPath Foundation's terms](https://signpath.org/terms), Microsoft's
[code signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options),
and [Apple's enrollment page](https://developer.apple.com/support/enrollment/), all read in December 2026.
