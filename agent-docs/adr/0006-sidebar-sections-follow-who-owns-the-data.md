# Sidebar sections follow who owns the data

This extends ADR 0004 (one window with a sidebar and pages).
The sidebar was one flat list of pages under the Language picker, so it didn't say which pages edit the whole Project and which edit only the picked Language,
and a daughter's Sound Changes opened in a dialog from its Overview card.

## Decision

The sidebar has three labelled sections, and a page goes in the section that owns the data it edits:

- **Project**: data on `Project` itself, shared by every Language, which doesn't change when you pick another Language.
  That's the **Overview** (every Language, the family graph, and adding and removing Languages),
  **Scripts** (Scripts and their Glyphs are on the Project, and any Language can write with them),
  and **Project Settings…** (the Gloss Language). Settings is still a dialog, so its button ends with an ellipsis and doesn't stay checked.
- **Language**: data on a `Language`, so the page follows the picker. The picker heads this section.
  That's **Phonology**, **Phonotactics**, **Lexicon**, **Grammar**, **Orthographies** (they write with the Project's Scripts, but each Language has its own), and **Texts**.
- **Family**: data on the Descent links into the picked Language, which belong to neither Language alone.
  That's the **Sound Changes** page (every Language Change on those links, not only Sound Changes) and **Intermediate Stages…**,
  with whether the Language is out of date. The section only shows for a Language with parents or daughters.
  A Language with daughters gets a button per daughter that switches to it and opens the Changes into it, since a parent has no links into it of its own.

Some Project data has no page of its own and is edited where it's used: Tags in the Entry editor and Scopes, and Descent links from the Overview cards.
That's fine as long as the page that edits it is in the section that matches what it mostly edits.

Picking another Language keeps the open page, since every Project and Language page makes sense for any Language.
The Sound Changes page doesn't for a Language without parents, so the window goes to the Overview then.

### Sound Changes is a page, and Recalculate is the one place Changes are applied

`SoundChangesPage` (`src/sound_changes_page.py`) replaces `SoundChangesDialog` with every feature it had, and the Overview cards and the View menu open it.
Edits to the Changes go straight into the Project, like on every page (ADR 0004), and mark the daughter out of date.
The daughter's Forms and Grammar only change when it's Recalculated (ADR 0001), and the page has a **Recalculate** button for that,
which calls the same `App.recalculate` as the Overview card. There's no "apply on close" step, since a page doesn't close:
the dialog never applied the Changes on close either, it only refreshed the window, which the page now does on every edit.

### Intermediate Stages stay a dialog

The Stages dialog is a view of the Lexicon and Grammar at a point between Changes, plus Promote, which turns a Stage into a Language and so changes the sidebar itself.
It's opened from the Family section and the Overview card. Making it a page wouldn't add anything, and keeping it a dialog leaves the Sound Changes page as the one place the Changes are edited.

## Considered Options

- **Keep the flat list and add Sound Changes to it**: the smallest change, but it still mixes Project and Language pages and shows a page that's empty for most Languages.
- **Put Scripts in the Language section**, next to Orthographies: closer to where they're used, but a Script edit reaches every Language, which is what the sections are meant to show.
- **Recalculate as you edit**: no out-of-date state at all, but Recalculating is slow on a big Lexicon, it reports what changed, and it can overwrite hand edits that aren't Exceptions,
  so it stays a step you take on purpose.

## Consequences

- New pages pick a section by this rule, and `PROJECT_NAV`, `LANGUAGE_NAV`, and `FAMILY_NAV` in `src/main.py` list them. The View menu's **Ctrl+1** to **Ctrl+9** follow the sidebar's order, so Scripts moved from **Ctrl+6** to **Ctrl+2**.
- The sidebar's sections scroll, so the Family section fits a short window.
- Tests that used to open the dialog build a `SoundChangesPage` with the Project and daughter instead.
