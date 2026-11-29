# wwformat/registry.py

from enum import IntEnum, unique

from google.protobuf.message import Message
from google.protobuf.message_factory import GetMessageClass

from wwformat import wordweaver_pb2 as pb
from wwformat.container import PATCH_TYPE_ID

# Every chunk type ID lives here, so nobody reuses one by accident.
# Odd IDs are critical (a reader must understand them), even IDs are ancillary (safe to skip).
# NOTE: never change or reuse an ID once it has shipped, only add new ones.
@unique
class ChunkType(IntEnum):
    STRING_TABLE = 1
    PROJECT = 3
    LANGUAGES = 5
    PHONEMES = 7
    ENTRIES = 9
    DEFINITIONS = 11
    TAGS = 13
    PHONEME_CLASSES = 15
    ALLOPHONE_RULES = 17
    # 19 is unused, and 23 is held for Phonotactic Constraints.
    SYLLABLE_STRUCTURES = 21
    PHONOTACTIC_CONSTRAINTS = 23
    PARTS_OF_SPEECH = 25
    GRAMMATICAL_CATEGORIES = 27
    CATEGORY_VALUES = 29
    INFLECTION_CLASSES = 31
    INFLECTION_RULES = 33
    IRREGULAR_FORMS = 35
    DERIVATION_RULES = 37
    # 43 to 61 are held for the Descent spec, so its tables don't collide with other specs' ones.
    DESCENTS = 43
    ETYMONS = 45
    LANGUAGE_CHANGES = 49
    EXCEPTIONS = 51
    INTERMEDIATE_STAGES = 53
    # 63-81 are for Scripts, Orthographies, and Texts (spec #22).
    SCRIPTS = 63
    GRAPHEMES = 65
    ORTHOGRAPHIES = 67
    SPELLING_RULES = 69
    ENTRY_SPELLING_RULES = 71
    COMPOSITION_RULES = 73
    TEXTS = 75
    SENTENCES = 77
    # 83-99 are for Glyphs, fonts, and Keyboard Layouts (spec #24).
    GLYPHS = 83
    # The raw drawings of Freehand Glyphs are ancillary: without them a Glyph still has its outline, it just can't be refitted.
    FREEHAND_DRAWINGS = 88
    # 93-97 are for Keyboard Layouts (spec #24).
    KEYBOARD_LAYOUTS = 93
    # 103 to 109 are held for the computed daughter Grammar (ADR 0005).
    GRAMMAR_EXCEPTIONS = 103
    # Patches sit at the top of the one-byte range so record tables can keep counting up from the bottom.
    # The container needs to know it too, to drop a cut-off patch.
    PATCH = PATCH_TYPE_ID

def is_critical(type_id: int) -> bool:
    return type_id % 2 == 1

# Chunks that hold a single message.
SINGLE_MESSAGES: dict[ChunkType, type[Message]] = {
    ChunkType.STRING_TABLE: pb.StringTable,
    ChunkType.PROJECT: pb.ProjectInfo,
}

# Chunks that hold a table of records, each with a stable `id`.
# To add a new record type, add its messages to the .proto, give it a chunk type above, and list it here.
# Patches find records by table and ID, so a new table gets patch saves without any extra work.
RECORD_TABLES = {
    ChunkType.LANGUAGES: pb.LanguageTable,
    ChunkType.PHONEMES: pb.PhonemeTable,
    ChunkType.ENTRIES: pb.EntryTable,
    ChunkType.DEFINITIONS: pb.DefinitionTable,
    ChunkType.TAGS: pb.TagTable,
    ChunkType.PHONEME_CLASSES: pb.PhonemeClassTable,
    ChunkType.ALLOPHONE_RULES: pb.AllophoneRuleTable,
    ChunkType.SYLLABLE_STRUCTURES: pb.SyllableStructureTable,  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
    ChunkType.PHONOTACTIC_CONSTRAINTS: pb.PhonotacticConstraintTable,  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
    ChunkType.PARTS_OF_SPEECH: pb.PartOfSpeechTable,
    ChunkType.GRAMMATICAL_CATEGORIES: pb.GrammaticalCategoryTable,
    ChunkType.CATEGORY_VALUES: pb.CategoryValueTable,
    ChunkType.INFLECTION_CLASSES: pb.InflectionClassTable,
    ChunkType.INFLECTION_RULES: pb.InflectionRuleTable,
    ChunkType.IRREGULAR_FORMS: pb.IrregularFormTable,
    ChunkType.DERIVATION_RULES: pb.DerivationRuleTable,
    ChunkType.DESCENTS: pb.DescentTable,
    ChunkType.ETYMONS: pb.EtymonTable,
    ChunkType.LANGUAGE_CHANGES: pb.LanguageChangeTable,
    ChunkType.EXCEPTIONS: pb.DescentExceptionTable,
    ChunkType.INTERMEDIATE_STAGES: pb.IntermediateStageTable,
    ChunkType.SCRIPTS: pb.ScriptTable,
    ChunkType.GRAPHEMES: pb.GraphemeTable,
    ChunkType.ORTHOGRAPHIES: pb.OrthographyTable,
    ChunkType.SPELLING_RULES: pb.SpellingRuleTable,
    ChunkType.ENTRY_SPELLING_RULES: pb.EntrySpellingRuleTable,
    ChunkType.COMPOSITION_RULES: pb.CompositionRuleTable,
    ChunkType.TEXTS: pb.TextTable,
    ChunkType.SENTENCES: pb.SentenceTable,
    ChunkType.GLYPHS: pb.GlyphTable,
    ChunkType.FREEHAND_DRAWINGS: pb.FreehandDrawingTable,  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
    ChunkType.KEYBOARD_LAYOUTS: pb.KeyboardLayoutTable,
    ChunkType.GRAMMAR_EXCEPTIONS: pb.GrammarExceptionTable,  # pyright: ignore[reportAttributeAccessIssue]  Generated protobuf module.
}

def record_class(table: ChunkType) -> type[Message]:
    """Get the record message for a table, like pb.Phoneme for PHONEMES."""
    return GetMessageClass(RECORD_TABLES[table].DESCRIPTOR.fields_by_name["records"].message_type)
