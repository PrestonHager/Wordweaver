.. _Installation:

Installation
============

Wordweaver runs on Windows, macOS and Linux.
It's free, and you don't need to install anything else first.

Every version is on the `releases page <https://github.com/PrestonHager/Wordweaver/releases/latest>`_.
Scroll down to **Assets** and download the one file for your computer.
In the file names, *<version>* is the version number, like *0.1.0*.

=====================  ====================================================
Computer               File to download
=====================  ====================================================
Windows                ``Wordweaver-<version>-windows-x86_64-setup.exe``
macOS (Apple silicon)  ``Wordweaver-<version>-macos.dmg``
macOS (Intel)          ``Wordweaver-<version>-macos-intel.dmg``
Linux                  ``Wordweaver-<version>-linux-x86_64.AppImage``
=====================  ====================================================

Version 0.1.0 has no download for Intel Macs, and doesn't open a ``.wwproj`` file when you double-click it. Both came in version 0.2.0.

.. note::

   Wordweaver's downloads aren't code signed yet.
   Code signing is a certificate, bought from a company Windows and macOS trust, that proves who made an app.
   Without it, Windows and macOS warn you the first time you open Wordweaver.
   The steps below say how to get past the warning.
   If you'd like to be sure the file is the one we published, see `Checking your download`_.
   We plan to sign the Windows downloads through SignPath Foundation: see the :doc:`code_signing_policy`.

Windows
-------

Wordweaver needs 64-bit Windows 10 or 11.

1. Download ``Wordweaver-<version>-windows-x86_64-setup.exe`` from the `releases page <https://github.com/PrestonHager/Wordweaver/releases/latest>`_.
2. Open it from your Downloads folder.
3. Windows may show a blue box that says *Windows protected your PC*.
   This is Microsoft Defender SmartScreen, which warns about apps that aren't code signed.
   Click **More info**, then **Run anyway**.
4. Windows asks whether to let the installer make changes to your device. Click **Yes**.
   It needs this to install into your Program Files folder.
5. The installer lets you pick what to install. Keep **Open .wwproj files with Wordweaver** and **Start Menu Shortcuts** ticked, and click **Next**.
6. Pick the folder to install into, or keep the one it suggests, and click **Install**.
7. When it says *Completed*, click **Close**.

To open Wordweaver, open the Start menu, and type *Wordweaver*, or find the **Wordweaver** folder in the list of apps.

Double-click a ``.wwproj`` file to open it in Wordweaver.
If another program opens instead, right-click the file, pick **Open with** → **Choose another app**, and pick Wordweaver.

macOS
-----

Wordweaver needs macOS 14 or newer.
There are two downloads: one for Macs with Apple silicon (an M1 chip or newer), and one for Macs with an Intel processor.
To see which you have, open the Apple menu → **About This Mac**: it shows a **Chip** for Apple silicon, or a **Processor** for Intel.

1. Download ``Wordweaver-<version>-macos.dmg`` for Apple silicon, or ``Wordweaver-<version>-macos-intel.dmg`` for Intel, from the `releases page <https://github.com/PrestonHager/Wordweaver/releases/latest>`_.
2. Double-click the ``.dmg`` file to open it. A window opens with the Wordweaver app in it.
3. Drag **Wordweaver** into your **Applications** folder.
4. Eject the disk image: click the eject button next to *Wordweaver* in the Finder's sidebar.

The first time you open Wordweaver, macOS's Gatekeeper may say it can't check the app for malicious software, because it isn't code signed.
To open it anyway, do one of these:

- In **Applications**, Control-click **Wordweaver** (or right-click it), pick **Open**, then click **Open** again.
- Or try to open it once, then go to **System Settings** → **Privacy & Security**, scroll down to the message about Wordweaver, and click **Open Anyway**.

After that, Wordweaver opens like any other app, from Applications, Launchpad or Spotlight.
You can also double-click a ``.wwproj`` file to open it in Wordweaver.
If macOS says Wordweaver *is damaged and can't be opened*, see `Troubleshooting`_.

Linux
-----

Wordweaver comes as an AppImage: a single file that runs on most 64-bit Linux distributions, with nothing to install.

1. Download ``Wordweaver-<version>-linux-x86_64.AppImage`` from the `releases page <https://github.com/PrestonHager/Wordweaver/releases/latest>`_.
2. Move it wherever you like to keep apps, like a folder called *Applications* in your home folder.
3. Let it run as a program.
   In your file manager, right-click it, pick **Properties**, and turn on **Allow executing file as program** (the wording differs between desktops).
   Or in a terminal:

   .. code-block:: bash

       chmod +x Wordweaver-<version>-linux-x86_64.AppImage

4. Double-click it to open Wordweaver, or run it from the terminal:

   .. code-block:: bash

       ./Wordweaver-<version>-linux-x86_64.AppImage

To open a Project from a terminal, put its file after the AppImage's name.
To open ``.wwproj`` files by double-clicking, add the AppImage to your desktop with a tool like AppImageLauncher or Gear Lever.

AppImages need FUSE 2 to run.
Most desktop distributions have it, but recent Ubuntu releases don't install it by default.
On Ubuntu 22.04 or older, and on Debian, install it with:

.. code-block:: bash

    sudo apt install libfuse2

On Ubuntu 24.04 or newer, the package is called ``libfuse2t64``:

.. code-block:: bash

    sudo apt install libfuse2t64

On Fedora, the package is ``fuse-libs``.
If it still doesn't start, see `Troubleshooting`_.

Checking your download
----------------------

Each release has a file called ``SHA256SUMS`` next to the downloads.
It lists a checksum for each file: a long code that changes if even one byte of the file is different.
Checking it is optional, but it tells you the file wasn't damaged or changed on the way to you.

Download ``SHA256SUMS`` into the same folder as your download, open a terminal there, and run the command for your computer.

On Windows, in PowerShell:

.. code-block:: powershell

    Get-FileHash .\Wordweaver-<version>-windows-x86_64-setup.exe -Algorithm SHA256

On macOS, in Terminal (on an Intel Mac, use the file name that ends in ``-macos-intel.dmg``):

.. code-block:: bash

    shasum -a 256 Wordweaver-<version>-macos.dmg

On Windows and macOS, compare the code it prints with the one next to the file's name in ``SHA256SUMS``. They should match exactly
(PowerShell prints it in capitals, which doesn't matter).

On Linux, this checks it for you, and prints *OK* if it matches:

.. code-block:: bash

    sha256sum --check --ignore-missing SHA256SUMS

If the codes don't match, delete the file and download it again.

First launch
------------

When Wordweaver opens, it shows the welcome page, with two big buttons:

- **New Project** starts fresh with one Language.
- **Open Project** picks up a ``.wwproj`` file you saved before, or one someone sent you.

A Project is one ``.wwproj`` file, which holds your Languages and everything in them.
You choose where to save it, so keep it somewhere you back up.

To make your first Language step by step, go on to :doc:`getting_started`.

Updating
--------

Wordweaver checks for a new version when it starts, at most once a day.
If there is one, it shows you what's new and offers to install it:

- **Install** downloads the update, asks you to save your Project if it has changes, and opens your Project again on the new version.
  The button is called *Install update*, *Install Update* or *Install and Restart*, depending on your computer.
  On Windows, it also asks whether to let the installer make changes to your device. Click **Yes**.
- **Remind me later** asks again another day. A **Wordweaver X is available** button stays at the right end of the status bar until then.
- **Skip this version** doesn't mention that version again.

If you're up to date, or the check fails because you're offline, it shows nothing.
To check straight away, click **Help** → **Check for Updates**. It always tells you the result.

Before it installs an update, Wordweaver checks that it's signed with our key, and refuses it if it isn't.

You can change how updates work in the **Help** menu:

- **Check for Updates Automatically** is on. Untick it to stop the daily check.
- **Install Updates Automatically** is off. Tick it to download updates without being asked, and install them when you quit.
- **Include Pre-releases** is off. Tick it to try new versions before they're finished. Keep copies of your Projects if you do.

The check only asks GitHub for the list of versions. It sends nothing from your Projects.

Some copies of Wordweaver can't install updates themselves: version 0.3.0 and older, and ones run from the source code or installed with Nix.
A Linux one also can't if it's in a folder you're not allowed to change.
They open the release page instead. Download the new version there and install it the same way as the first time:

- On Windows, run the new installer. It installs over the old version, in the same folder.
- On macOS, drag the new Wordweaver into Applications, and pick **Replace** when it asks.
- On Linux, make the new AppImage executable and run it, then delete the old one.

Updating doesn't touch your Projects, since they're your own files, saved wherever you put them.

Optional extras
---------------

Two parts of the Translator page need extra packages that the downloads above don't include:

- The **Analyzer**, which reads text in your Gloss Language so the Translator can turn it into your Language.
  See :ref:`installing-the-analyzer`.
- The **LLM sense picker**, which can ask Anthropic's Claude to pick each word's meaning. It's off unless you turn it on.
  See :ref:`using-an-llm-to-pick-senses`.

For now, you can only add these to Wordweaver when you run it from source, not to the downloaded app.
The rest of the app, including the Translator's **Back from** direction, works without them.

Running from source
-------------------

To run the latest code from the repository, or to help develop Wordweaver, see :doc:`contributing`.

Uninstalling
------------

Uninstalling Wordweaver doesn't delete your Projects.

- On Windows, open **Settings** → **Apps** → **Installed apps**, find **Wordweaver**, and pick **Uninstall**.
  Or open the **Wordweaver** folder in the Start menu and click **Uninstall**.
- On macOS, drag **Wordweaver** from Applications to the Trash.
- On Linux, delete the AppImage file.

Troubleshooting
---------------

**On Linux, Wordweaver doesn't start.**
Run the AppImage from a terminal to see the error.

- If it mentions FUSE or ``libfuse.so.2``, install FUSE 2 as shown in `Linux`_.
- If it mentions a Qt platform plugin, ``xcb``, ``libxkbcommon`` or ``libEGL``, your system is missing a library Qt needs to draw windows.
  On Ubuntu or Debian, install them with:

  .. code-block:: bash

      sudo apt install libxkbcommon-x11-0 libegl1 libxcb-cursor0

  On Fedora, use ``sudo dnf install libxkbcommon-x11 mesa-libEGL xcb-util-cursor``.

**On Windows, nothing happens when I open the installer.**
Check whether SmartScreen's *Windows protected your PC* box is hiding behind another window, and click **More info**, then **Run anyway**.

**macOS says Wordweaver "is damaged and can't be opened".**
The app isn't damaged. macOS says this about some apps it downloaded that aren't code signed.
After dragging Wordweaver to Applications, open Terminal and run:

.. code-block:: bash

    xattr -dr com.apple.quarantine /Applications/Wordweaver.app

This removes the "downloaded from the internet" mark from the app, so macOS opens it.

**Something else went wrong.**
Please `report a bug on GitHub <https://github.com/PrestonHager/Wordweaver/issues>`_.
Say which version of Wordweaver you have (it's in **Help** → **About**, or press F1), your operating system, and what happened.
Anything Wordweaver printed in a terminal helps too.

For help using the app itself, see the :doc:`user_guide`.
