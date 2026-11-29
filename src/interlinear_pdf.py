# interlinear_pdf.py
#
# A Text's Interlinear Glosses as a PDF, to print or share. Each Sentence is one numbered example, with a column per word:
#
#     (1)  shati    miranu.
#          /ʃati/   /miranu/
#          ʃat-i    mira-nu
#          cat-PL   see-PST.PL
#     ‘The cats saw.’
#
# The lines come from interlinear.py, so they match what the Interlinear Gloss view shows, with the word's whole Form in IPA
# added under its spelling. When the first line is already in IPA, because there's no Orthography, that line is left out.
#
# - Grammatical glosses like PST, and the Language's Value abbreviations, are set in small caps, by the same rule as the
#   LaTeX export (gloss_pieces in interlinear.py).
# - Examples are numbered by where the Sentence is in the Text, so picking a few Sentences keeps the numbers they'd have
#   in the whole Text, and a reader can match them up.
# - It's built as a Document and rendered by pdf_document.py, which embeds the IPA font, like the other PDF exports.
#
# NOTE: A first line in an invented Script is in Private Use code points, which the IPA font doesn't have, so it prints as boxes
# until the PDF path can embed the Script's own font (#268).

from collections.abc import Iterable
from typing import TYPE_CHECKING

from interlinear import PRIMARY, InterlinearGloss, InterlinearWord, OrthographyChoice, gloss_pieces, interlinear_gloss, value_abbreviations
from orthography import Orthography
from pdf_document import Document, Heading, InterlinearBlock, Paragraph, Run
from texts import Sentence, Text

if TYPE_CHECKING:
    from wordweaver_project import Language

def build_interlinear(language: "Language", text: Text, sentences: Iterable[Sentence] | None = None,
                      orthography: Orthography | OrthographyChoice | None = PRIMARY) -> Document:
    """A Text's Interlinear Glosses as a Document, one numbered example per Sentence, in the order they're in the Text.

    :param sentences: The Sentences to put in, or None for all of them.
    :param orthography: What the first line is spelled in, like in interlinear_gloss.
    :raises ValueError: If the Text isn't one of the Language's, or a Sentence isn't in the Text.
    """
    if language.texts.get(text.id) is not text:
        raise ValueError(f"Text {text.id} isn't in {language.name}")
    picked = None if sentences is None else {s.id for s in sentences}
    if picked is not None and not picked <= {s.id for s in text.sentences}:
        raise ValueError(f"A Sentence isn't in the Text {text.name}")
    if orthography is PRIMARY:
        orthography = language.orthographies.primary
    assert not isinstance(orthography, OrthographyChoice)

    spelled_in = f"spelled in {orthography.name}" if orthography is not None else "in IPA"
    document = Document(f"{text.name}: Interlinear Glosses", author=language.name)
    document.add(Heading(text.name), Paragraph((Run(f"Interlinear Glosses in {language.name}, {spelled_in}", italic=True),)))
    abbreviations = value_abbreviations(language)
    for number, sentence in enumerate(text.sentences, 1):
        if picked is None or sentence.id in picked:
            document.add(example_block(interlinear_gloss(language, sentence, orthography), number, abbreviations))
    return document

def example_block(gloss: InterlinearGloss, number: int, abbreviations: frozenset[str] = frozenset()) -> InterlinearBlock:
    """One Sentence's Interlinear Gloss as a block: the example's number in its own column, then a column for each word.

    A word's lines are its spelling, its Form (unless the spelling is already IPA), its Morphemes, and its Gloss,
    with the grammatical glosses in small caps.
    """
    with_form = gloss.orthography is not None
    lines = 4 if with_form else 3
    columns: list[tuple[str | tuple[Run, ...], ...]] = [(f"({number})",) + ("",) * (lines - 1)]
    for word in gloss.words:
        column: list[str | tuple[Run, ...]] = [word.text]
        if with_form:
            column.append(word_form(word))
        column += [word.morphemes, gloss_runs(word.gloss, abbreviations)]
        columns.append(tuple(column))
    return InterlinearBlock(tuple(columns), gloss.translation_line)

def word_form(word: InterlinearWord) -> str:
    """A column's word's whole Form in IPA between slashes, like /ʃati/, or blank if it has none, like a word not in the Lexicon."""
    token = word.word
    form = token.resolved.form if token is not None else None
    return f"/{form}/" if form is not None and str(form) else ""

def gloss_runs(gloss: str, abbreviations: frozenset[str] = frozenset()) -> tuple[Run, ...]:
    """A Gloss as Runs, with its grammatical glosses in small caps, like cat- and then PL in small caps."""
    return tuple(Run(text, small_caps=small_caps) for text, small_caps in gloss_pieces(gloss, abbreviations))

__all__ = ["build_interlinear", "example_block", "gloss_runs", "word_form"]
