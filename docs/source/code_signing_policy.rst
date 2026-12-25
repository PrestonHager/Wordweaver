.. _code-signing-policy:

Code signing policy
===================

A code signature proves who a download came from, and that nobody has changed it since.

**Wordweaver's downloads aren't signed yet.**
We plan to sign the Windows downloads through SignPath Foundation, which signs open-source projects for free, once it accepts Wordweaver.
From then on, this applies to them:

   Free code signing provided by `SignPath.io <https://about.signpath.io>`_, certificate by `SignPath Foundation <https://signpath.org>`_

Windows will then show *SignPath Foundation* as the publisher.
Until then, :ref:`Installation` says how to check a download.

What gets signed
----------------

Only Wordweaver's own Windows app and installer, built by `GitHub Actions <https://github.com/PrestonHager/Wordweaver/actions>`_
from the code in the `Wordweaver repository <https://github.com/PrestonHager/Wordweaver>`_.
A person approves each one before it's signed.

Updates that Wordweaver installs by itself are signed separately, on every computer, with a key of our own.
Wordweaver refuses an update without that signature.

Who's responsible
-----------------

- Author, reviewer and approver: `Preston Hager <https://github.com/PrestonHager>`_

Changes from anyone else are reviewed before they go in.

.. _privacy:

Privacy
-------

Wordweaver has no accounts, ads or usage tracking.
Your Projects stay on your computer, unless you turn on the LLM sense picker, which sends sentences from them.
Wordweaver goes online for these:

- **Checking for updates.** At most once a day when it starts, and whenever you click **Help** → **Check for Updates**,
  Wordweaver asks GitHub for the number of the latest version.
  GitHub sees your IP address and which version of Wordweaver you have, and nothing from your Projects.
  To turn off the daily check, untick **Help** → **Check for Updates Automatically**.
- **Installing updates.** When you choose to install one, or turned on **Install Updates Automatically**, Wordweaver downloads it from GitHub,
  which sees the same.
- **Downloading dictionaries.** The first time you link a word to Concepticon or WordNet, or the Translator needs a dictionary,
  Wordweaver asks before it downloads one. The site it comes from sees your IP address, and nothing from your Projects.
- **The LLM sense picker.** It's off unless you turn it on, and the downloads don't include it.
  If you do, each sentence you translate goes to Anthropic, with the possible meanings of its words.
  **Smooth with LLM** sends the Sentence's word-by-word gloss and its free translation too. See :ref:`using-an-llm-to-pick-senses`.

`GitHub <https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement>`_ and
`Anthropic <https://www.anthropic.com/legal/privacy>`_ have their own privacy policies.
