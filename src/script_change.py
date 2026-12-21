# script_change.py
#
# Moving an Orthography onto another of the Project's Scripts, with the Graphemes it writes with and their Glyphs, like
# taking a seeded logography off a shared Script and onto its own, so it gets its own font and Keyboard Layout (#308).
# No Qt here, so it's easy to test. The Orthography card and Seed from Unused Words drive it.
#
# An Orthography only writes Graphemes of its own Script, and its rules point at them by ID. IDs are unique in the
# Project, so a Grapheme that's moved to the other Script keeps its ID, code point and Glyph, and every rule that wrote it
# still does. A Grapheme something else still needs where it is, like another Orthography's rules, is copied instead:
# the copy gets a new ID, and this Orthography's rules are pointed at it.

from dataclasses import dataclass, replace

from orthography import Orthography
from wordweaver_project import Project
from writing import Grapheme, Script

@dataclass(frozen=True)
class ScriptChange:
    """What moving an Orthography to another Script does with each Grapheme it writes with.

    `moved` go to the target as they are. `copied` stay where they are and the target gets a copy, since something else
    still uses them there (`kept_for` says what, by Grapheme ID), or since a copy was asked for.
    `matched` are already in the target: a Grapheme with the same code point there, which the rules write instead.
    """
    orthography: Orthography
    source: Script
    # None while it's planned for a new Script that isn't made yet.
    target: Script | None
    moved: tuple[Grapheme, ...]
    copied: tuple[Grapheme, ...]
    matched: tuple[tuple[Grapheme, Grapheme], ...]
    kept_for: dict[int, tuple[str, ...]]

    @property
    def count(self) -> int:
        """How many Graphemes the Orthography writes with."""
        return len(self.moved) + len(self.copied) + len(self.matched)

def graphemes_written(orthography: Orthography) -> list[Grapheme]:
    """Every Grapheme of its Script an Orthography writes with, in the Script's order.

    That's the ones its Spelling Rules, Entry rules, word separator, punctuation and Collation Order name,
    and the Components they're built from, so their composed Glyphs come along.
    """
    script = orthography.script
    wanted = set(_grapheme_ids(orthography))
    # The Components they're built from, and theirs.
    pending = list(wanted)
    while pending:
        grapheme = script.get_grapheme(pending.pop())
        if grapheme is None:
            continue
        for component in grapheme.components:
            if component.grapheme_id not in wanted:
                wanted.add(component.grapheme_id)
                pending.append(component.grapheme_id)
    return [grapheme for grapheme in script if grapheme.id in wanted]

def _grapheme_ids(orthography: Orthography) -> list[int]:
    # The Grapheme IDs an Orthography's rules and Conventions name, removed ones too.
    conventions = orthography.conventions
    ids = [id for rule in orthography.rules for id in rule.grapheme_ids]
    ids += [id for rule in orthography.entry_rules for id in rule.grapheme_ids]
    if conventions.separator_id is not None:
        ids.append(conventions.separator_id)
    ids += [id for graphemes in conventions.punctuation.values() for id in graphemes]
    ids += list(orthography._collation)
    return ids

def plan_script_change(project: Project, orthography: Orthography, target: Script | None, copy: bool = False) -> ScriptChange:
    """What change_script would do, without doing it. A target of None plans it for a new, empty Script.

    A Grapheme is copied rather than moved if `copy` is set, or another Orthography on the same Script writes with it, or a
    Grapheme that's staying there is built from it. A Grapheme the target already has the code point of, outside the
    Private Use Areas, like a Latin letter both Scripts have, isn't brought along: the rules write the target's instead.

    :raises ValueError: If the target is the Script the Orthography already writes with, or isn't in the Project.
    """
    source = orthography.script
    if target is not None and target not in project.scripts:
        raise ValueError(f"{target.name} isn't one of the Project's Scripts")
    if target is source:
        raise ValueError(f"{orthography.name} already writes with {source.name}")
    bringing = graphemes_written(orthography)
    users = _other_users(project, orthography)
    matched, rest = [], []
    for grapheme in bringing:
        same = (target.grapheme_for(grapheme.code_point) if target is not None and grapheme.code_point is not None and not grapheme.is_private_use
                else None)
        if same is not None:
            matched.append((grapheme, same))
        else:
            rest.append(grapheme)
    # Something that stays on the source Script and is built from a Grapheme that's leaving keeps it too.
    leaving = {grapheme.id for grapheme in rest}
    kept_for: dict[int, tuple[str, ...]] = {}
    for grapheme in rest:
        reasons = list(users.get(grapheme.id, ()))
        builders = [user.name for user in source.graphemes_using(grapheme) if user.id not in leaving]
        if builders:
            reasons.append(f"{', '.join(builders)} in {source.name}")
        if reasons:
            kept_for[grapheme.id] = tuple(reasons)
    # A Grapheme that stays makes the ones it's built from stay too, so its Glyph isn't broken.
    staying = set(leaving) if copy else set(kept_for)
    changed = not copy
    while changed:
        changed = False
        for grapheme in rest:
            if grapheme.id in staying:
                for component in grapheme.components:
                    if component.grapheme_id in leaving and component.grapheme_id not in staying:
                        staying.add(component.grapheme_id)
                        kept_for.setdefault(component.grapheme_id, (f"{grapheme.name}, which is copied",))
                        changed = True
    moved = tuple(grapheme for grapheme in rest if grapheme.id not in staying)
    copied = tuple(grapheme for grapheme in rest if grapheme.id in staying)
    return ScriptChange(orthography, source, target, moved, copied, tuple(matched), kept_for if not copy else {})

def _other_users(project: Project, orthography: Orthography) -> dict[int, list[str]]:
    # For each Grapheme of the Orthography's Script, the other Orthographies that write with it, like "Roman (Testish)".
    users: dict[int, list[str]] = {}
    for language in project.languages:
        for other in language.orthographies.using(orthography.script):
            if other is orthography:
                continue
            for id in dict.fromkeys(_grapheme_ids(other)):
                users.setdefault(id, []).append(f"{other.name} ({language.name})")
    return users

def change_script(project: Project, orthography: Orthography, target: Script, copy: bool = False) -> ScriptChange:
    """Make an Orthography write with another Script, bringing the Graphemes it writes with, and their Glyphs, along.

    See plan_script_change for which are moved and which copied. A moved Grapheme keeps its ID, name, code point,
    Components and Glyph, and its keys in the old Script's Keyboard Layout are let go. A copy gets the same name,
    Components, Glyph, and code point, unless the target has that code point already, when it gets an automatic one.
    The Orthography's rules, Conventions and Collation Order are pointed at the copies and matches.

    :raises ValueError: Like plan_script_change. Nothing is changed then.
    """
    change = plan_script_change(project, orthography, target, copy)
    source = change.source
    assert target is not None
    new_ids = {grapheme.id: same.id for grapheme, same in change.matched}
    for grapheme in change.moved:
        source._take(grapheme)
        source.keyboard_layout._forget(grapheme)
        # A Private Use code point can only clash if one was typed in by hand, so it gets the next automatic one.
        if grapheme.code_point is not None and target.grapheme_for(grapheme.code_point) is not None:
            grapheme._code_point = target._assigner.next()
        target._append(grapheme)
    copies = []
    for grapheme in change.copied:
        code_point = grapheme.code_point if grapheme.code_point is not None and target.grapheme_for(grapheme.code_point) is None else None
        copy_of = target.add_grapheme(code_point, grapheme.name)
        # It evolved from the same Source Grapheme as the one it copies, which stays where it is.
        copy_of._source_id = grapheme._source_id
        new_ids[grapheme.id] = copy_of.id
        copies.append((grapheme, copy_of))
    # Components point at Graphemes in their own Script, so the moved ones and copies point at what's in the target now.
    for grapheme in change.moved:
        if any(c.grapheme_id in new_ids for c in grapheme.components):
            grapheme._components = [replace(c, grapheme_id=new_ids.get(c.grapheme_id, c.grapheme_id)) for c in grapheme.components]
    for grapheme, copy_of in copies:
        copy_of._components = [replace(c, grapheme_id=new_ids.get(c.grapheme_id, c.grapheme_id)) for c in grapheme.components]
    for grapheme, copy_of in copies:
        _copy_glyph(project, grapheme, copy_of)
    orthography._move_to(target, new_ids)
    return change

def _copy_glyph(project: Project, grapheme: Grapheme, copy_of: Grapheme):
    # A drawn Glyph is copied with its drawing and width. A composed one only needs its width, since it's built from the copies' Components.
    glyph = grapheme._glyph
    if glyph is None:
        return
    glyphs = project.glyphs
    if not glyph.is_composed:
        glyphs.set_outline(copy_of, glyph.outline, glyph.drawing, glyph.fitted_count if glyph.drawing is not None else None)
    if glyphs.get(copy_of) is not None:
        glyphs.set_advance_width(copy_of, glyph.advance_width)

def new_script_name(project: Project, orthography: Orthography) -> str:
    """A free name for a new Script of an Orthography's own, like "Glyphs" or "Glyphs 2", after the Orthography."""
    name, count = orthography.name, 1
    while project.scripts.find(name) is not None:
        count += 1
        name = f"{orthography.name} {count}"
    return name

__all__ = ["ScriptChange", "change_script", "graphemes_written", "new_script_name", "plan_script_change"]
