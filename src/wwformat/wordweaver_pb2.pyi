from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class LanguageKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LANGUAGE_KIND_LANGUAGE: _ClassVar[LanguageKind]
    LANGUAGE_KIND_PROTO_LANGUAGE: _ClassVar[LanguageKind]
    LANGUAGE_KIND_DIALECT: _ClassVar[LanguageKind]
    LANGUAGE_KIND_CREOLE: _ClassVar[LanguageKind]

class StressRule(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STRESS_RULE_INITIAL: _ClassVar[StressRule]
    STRESS_RULE_FINAL: _ClassVar[StressRule]
    STRESS_RULE_PENULTIMATE: _ClassVar[StressRule]
    STRESS_RULE_ANTEPENULTIMATE: _ClassVar[StressRule]
    STRESS_RULE_FREE: _ClassVar[StressRule]

class WordOrder(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WORD_ORDER_SOV: _ClassVar[WordOrder]
    WORD_ORDER_SVO: _ClassVar[WordOrder]
    WORD_ORDER_VSO: _ClassVar[WordOrder]
    WORD_ORDER_VOS: _ClassVar[WordOrder]
    WORD_ORDER_OVS: _ClassVar[WordOrder]
    WORD_ORDER_OSV: _ClassVar[WordOrder]
    WORD_ORDER_FREE: _ClassVar[WordOrder]

class MorphologicalType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MORPHOLOGICAL_TYPE_AGGLUTINATIVE: _ClassVar[MorphologicalType]
    MORPHOLOGICAL_TYPE_ISOLATING: _ClassVar[MorphologicalType]
    MORPHOLOGICAL_TYPE_FUSIONAL: _ClassVar[MorphologicalType]
    MORPHOLOGICAL_TYPE_POLYSYNTHETIC: _ClassVar[MorphologicalType]

class MorphemeRole(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MORPHEME_ROLE_WORD: _ClassVar[MorphemeRole]
    MORPHEME_ROLE_ROOT: _ClassVar[MorphemeRole]
    MORPHEME_ROLE_AFFIX: _ClassVar[MorphemeRole]

class AffixType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    AFFIX_TYPE_NONE: _ClassVar[AffixType]
    AFFIX_TYPE_PREFIX: _ClassVar[AffixType]
    AFFIX_TYPE_SUFFIX: _ClassVar[AffixType]
    AFFIX_TYPE_INFIX: _ClassVar[AffixType]
    AFFIX_TYPE_CIRCUMFIX: _ClassVar[AffixType]

class InfixEdge(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INFIX_EDGE_NONE: _ClassVar[InfixEdge]
    INFIX_EDGE_AFTER_FIRST: _ClassVar[InfixEdge]
    INFIX_EDGE_BEFORE_FIRST: _ClassVar[InfixEdge]
    INFIX_EDGE_AFTER_LAST: _ClassVar[InfixEdge]
    INFIX_EDGE_BEFORE_LAST: _ClassVar[InfixEdge]

class ConceptSource(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CONCEPT_SOURCE_NONE: _ClassVar[ConceptSource]
    CONCEPT_SOURCE_OPEN_ENGLISH_WORDNET: _ClassVar[ConceptSource]
    CONCEPT_SOURCE_OPEN_MULTILINGUAL_WORDNET: _ClassVar[ConceptSource]
    CONCEPT_SOURCE_CONCEPTICON: _ClassVar[ConceptSource]

class ContextKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CONTEXT_ANYTHING: _ClassVar[ContextKind]
    CONTEXT_WORD_BOUNDARY: _ClassVar[ContextKind]
    CONTEXT_PHONEME: _ClassVar[ContextKind]
    CONTEXT_PHONEME_CLASS: _ClassVar[ContextKind]
    CONTEXT_SOUND: _ClassVar[ContextKind]

class Requirement(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REQUIREMENT_ANY: _ClassVar[Requirement]
    REQUIREMENT_YES: _ClassVar[Requirement]
    REQUIREMENT_NO: _ClassVar[Requirement]

class ToneTest(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TONE_ANY: _ClassVar[ToneTest]
    TONE_IS: _ClassVar[ToneTest]
    TONE_IS_NOT: _ClassVar[ToneTest]
    TONE_NONE: _ClassVar[ToneTest]

class InflectionAction(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INFLECTION_ACTION_AFFIX: _ClassVar[InflectionAction]
    INFLECTION_ACTION_ROOT_CHANGE: _ClassVar[InflectionAction]

class IrregularOrigin(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    IRREGULAR_ORIGIN_HAND_MADE: _ClassVar[IrregularOrigin]
    IRREGULAR_ORIGIN_SUPPLETION: _ClassVar[IrregularOrigin]

class EtymonKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ETYMON_KIND_UNKNOWN: _ClassVar[EtymonKind]
    ETYMON_KIND_INHERITED: _ClassVar[EtymonKind]
    ETYMON_KIND_LOANWORD: _ClassVar[EtymonKind]
    ETYMON_KIND_CALQUE: _ClassVar[EtymonKind]

class ChangeKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CHANGE_KIND_UNKNOWN: _ClassVar[ChangeKind]
    CHANGE_KIND_SOUND: _ClassVar[ChangeKind]

class ScopeKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SCOPE_KIND_UNKNOWN: _ClassVar[ScopeKind]
    SCOPE_KIND_REGULAR: _ClassVar[ScopeKind]
    SCOPE_KIND_SPORADIC: _ClassVar[ScopeKind]

class WritingDirection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WRITING_DIRECTION_LEFT_TO_RIGHT: _ClassVar[WritingDirection]
    WRITING_DIRECTION_RIGHT_TO_LEFT: _ClassVar[WritingDirection]
    WRITING_DIRECTION_TOP_TO_BOTTOM: _ClassVar[WritingDirection]

class ComponentRole(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COMPONENT_ROLE_SHAPE: _ClassVar[ComponentRole]
    COMPONENT_ROLE_SEMANTIC: _ClassVar[ComponentRole]
    COMPONENT_ROLE_PHONETIC: _ClassVar[ComponentRole]

class ComponentPlacement(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COMPONENT_PLACEMENT_LEFT: _ClassVar[ComponentPlacement]
    COMPONENT_PLACEMENT_RIGHT: _ClassVar[ComponentPlacement]
    COMPONENT_PLACEMENT_ABOVE: _ClassVar[ComponentPlacement]
    COMPONENT_PLACEMENT_BELOW: _ClassVar[ComponentPlacement]
    COMPONENT_PLACEMENT_INSIDE: _ClassVar[ComponentPlacement]
    COMPONENT_PLACEMENT_AROUND: _ClassVar[ComponentPlacement]
    COMPONENT_PLACEMENT_OVER: _ClassVar[ComponentPlacement]

class GlyphPointKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    GLYPH_POINT_KIND_ON_CURVE: _ClassVar[GlyphPointKind]
    GLYPH_POINT_KIND_QUADRATIC: _ClassVar[GlyphPointKind]
    GLYPH_POINT_KIND_CUBIC: _ClassVar[GlyphPointKind]

class KeyboardLayer(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    KEYBOARD_LAYER_BASE: _ClassVar[KeyboardLayer]
    KEYBOARD_LAYER_SHIFT: _ClassVar[KeyboardLayer]
    KEYBOARD_LAYER_ALTGR: _ClassVar[KeyboardLayer]
    KEYBOARD_LAYER_SHIFT_ALTGR: _ClassVar[KeyboardLayer]

class WritingSystemType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WRITING_SYSTEM_TYPE_ALPHABET: _ClassVar[WritingSystemType]
    WRITING_SYSTEM_TYPE_ABJAD: _ClassVar[WritingSystemType]
    WRITING_SYSTEM_TYPE_ABUGIDA: _ClassVar[WritingSystemType]
    WRITING_SYSTEM_TYPE_SYLLABARY: _ClassVar[WritingSystemType]
    WRITING_SYSTEM_TYPE_LOGOGRAPHY: _ClassVar[WritingSystemType]
    WRITING_SYSTEM_TYPE_FEATURAL: _ClassVar[WritingSystemType]

class Capitalization(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CAPITALIZATION_NONE: _ClassVar[Capitalization]
    CAPITALIZATION_SENTENCE_START: _ClassVar[Capitalization]

class WordBreak(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WORD_BREAK_SPACE: _ClassVar[WordBreak]
    WORD_BREAK_SEPARATOR: _ClassVar[WordBreak]
    WORD_BREAK_NONE: _ClassVar[WordBreak]

class SpellingUnit(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SPELLING_UNIT_PHONEMES: _ClassVar[SpellingUnit]
    SPELLING_UNIT_SYLLABLE: _ClassVar[SpellingUnit]
    SPELLING_UNIT_VOWEL_MARK: _ClassVar[SpellingUnit]
LANGUAGE_KIND_LANGUAGE: LanguageKind
LANGUAGE_KIND_PROTO_LANGUAGE: LanguageKind
LANGUAGE_KIND_DIALECT: LanguageKind
LANGUAGE_KIND_CREOLE: LanguageKind
STRESS_RULE_INITIAL: StressRule
STRESS_RULE_FINAL: StressRule
STRESS_RULE_PENULTIMATE: StressRule
STRESS_RULE_ANTEPENULTIMATE: StressRule
STRESS_RULE_FREE: StressRule
WORD_ORDER_SOV: WordOrder
WORD_ORDER_SVO: WordOrder
WORD_ORDER_VSO: WordOrder
WORD_ORDER_VOS: WordOrder
WORD_ORDER_OVS: WordOrder
WORD_ORDER_OSV: WordOrder
WORD_ORDER_FREE: WordOrder
MORPHOLOGICAL_TYPE_AGGLUTINATIVE: MorphologicalType
MORPHOLOGICAL_TYPE_ISOLATING: MorphologicalType
MORPHOLOGICAL_TYPE_FUSIONAL: MorphologicalType
MORPHOLOGICAL_TYPE_POLYSYNTHETIC: MorphologicalType
MORPHEME_ROLE_WORD: MorphemeRole
MORPHEME_ROLE_ROOT: MorphemeRole
MORPHEME_ROLE_AFFIX: MorphemeRole
AFFIX_TYPE_NONE: AffixType
AFFIX_TYPE_PREFIX: AffixType
AFFIX_TYPE_SUFFIX: AffixType
AFFIX_TYPE_INFIX: AffixType
AFFIX_TYPE_CIRCUMFIX: AffixType
INFIX_EDGE_NONE: InfixEdge
INFIX_EDGE_AFTER_FIRST: InfixEdge
INFIX_EDGE_BEFORE_FIRST: InfixEdge
INFIX_EDGE_AFTER_LAST: InfixEdge
INFIX_EDGE_BEFORE_LAST: InfixEdge
CONCEPT_SOURCE_NONE: ConceptSource
CONCEPT_SOURCE_OPEN_ENGLISH_WORDNET: ConceptSource
CONCEPT_SOURCE_OPEN_MULTILINGUAL_WORDNET: ConceptSource
CONCEPT_SOURCE_CONCEPTICON: ConceptSource
CONTEXT_ANYTHING: ContextKind
CONTEXT_WORD_BOUNDARY: ContextKind
CONTEXT_PHONEME: ContextKind
CONTEXT_PHONEME_CLASS: ContextKind
CONTEXT_SOUND: ContextKind
REQUIREMENT_ANY: Requirement
REQUIREMENT_YES: Requirement
REQUIREMENT_NO: Requirement
TONE_ANY: ToneTest
TONE_IS: ToneTest
TONE_IS_NOT: ToneTest
TONE_NONE: ToneTest
INFLECTION_ACTION_AFFIX: InflectionAction
INFLECTION_ACTION_ROOT_CHANGE: InflectionAction
IRREGULAR_ORIGIN_HAND_MADE: IrregularOrigin
IRREGULAR_ORIGIN_SUPPLETION: IrregularOrigin
ETYMON_KIND_UNKNOWN: EtymonKind
ETYMON_KIND_INHERITED: EtymonKind
ETYMON_KIND_LOANWORD: EtymonKind
ETYMON_KIND_CALQUE: EtymonKind
CHANGE_KIND_UNKNOWN: ChangeKind
CHANGE_KIND_SOUND: ChangeKind
SCOPE_KIND_UNKNOWN: ScopeKind
SCOPE_KIND_REGULAR: ScopeKind
SCOPE_KIND_SPORADIC: ScopeKind
WRITING_DIRECTION_LEFT_TO_RIGHT: WritingDirection
WRITING_DIRECTION_RIGHT_TO_LEFT: WritingDirection
WRITING_DIRECTION_TOP_TO_BOTTOM: WritingDirection
COMPONENT_ROLE_SHAPE: ComponentRole
COMPONENT_ROLE_SEMANTIC: ComponentRole
COMPONENT_ROLE_PHONETIC: ComponentRole
COMPONENT_PLACEMENT_LEFT: ComponentPlacement
COMPONENT_PLACEMENT_RIGHT: ComponentPlacement
COMPONENT_PLACEMENT_ABOVE: ComponentPlacement
COMPONENT_PLACEMENT_BELOW: ComponentPlacement
COMPONENT_PLACEMENT_INSIDE: ComponentPlacement
COMPONENT_PLACEMENT_AROUND: ComponentPlacement
COMPONENT_PLACEMENT_OVER: ComponentPlacement
GLYPH_POINT_KIND_ON_CURVE: GlyphPointKind
GLYPH_POINT_KIND_QUADRATIC: GlyphPointKind
GLYPH_POINT_KIND_CUBIC: GlyphPointKind
KEYBOARD_LAYER_BASE: KeyboardLayer
KEYBOARD_LAYER_SHIFT: KeyboardLayer
KEYBOARD_LAYER_ALTGR: KeyboardLayer
KEYBOARD_LAYER_SHIFT_ALTGR: KeyboardLayer
WRITING_SYSTEM_TYPE_ALPHABET: WritingSystemType
WRITING_SYSTEM_TYPE_ABJAD: WritingSystemType
WRITING_SYSTEM_TYPE_ABUGIDA: WritingSystemType
WRITING_SYSTEM_TYPE_SYLLABARY: WritingSystemType
WRITING_SYSTEM_TYPE_LOGOGRAPHY: WritingSystemType
WRITING_SYSTEM_TYPE_FEATURAL: WritingSystemType
CAPITALIZATION_NONE: Capitalization
CAPITALIZATION_SENTENCE_START: Capitalization
WORD_BREAK_SPACE: WordBreak
WORD_BREAK_SEPARATOR: WordBreak
WORD_BREAK_NONE: WordBreak
SPELLING_UNIT_PHONEMES: SpellingUnit
SPELLING_UNIT_SYLLABLE: SpellingUnit
SPELLING_UNIT_VOWEL_MARK: SpellingUnit

class StringTable(_message.Message):
    __slots__ = ("strings",)
    STRINGS_FIELD_NUMBER: _ClassVar[int]
    strings: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, strings: _Optional[_Iterable[str]] = ...) -> None: ...

class ProjectInfo(_message.Message):
    __slots__ = ("name", "next_id", "gloss_language", "last_private_use_code_point")
    NAME_FIELD_NUMBER: _ClassVar[int]
    NEXT_ID_FIELD_NUMBER: _ClassVar[int]
    GLOSS_LANGUAGE_FIELD_NUMBER: _ClassVar[int]
    LAST_PRIVATE_USE_CODE_POINT_FIELD_NUMBER: _ClassVar[int]
    name: int
    next_id: int
    gloss_language: int
    last_private_use_code_point: int
    def __init__(self, name: _Optional[int] = ..., next_id: _Optional[int] = ..., gloss_language: _Optional[int] = ..., last_private_use_code_point: _Optional[int] = ...) -> None: ...

class Language(_message.Message):
    __slots__ = ("id", "name", "kind", "default_class_ids_start", "stress", "tones", "length", "stress_rule", "word_order", "morphological_type", "primary_orthography_id")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_CLASS_IDS_START_FIELD_NUMBER: _ClassVar[int]
    STRESS_FIELD_NUMBER: _ClassVar[int]
    TONES_FIELD_NUMBER: _ClassVar[int]
    LENGTH_FIELD_NUMBER: _ClassVar[int]
    STRESS_RULE_FIELD_NUMBER: _ClassVar[int]
    WORD_ORDER_FIELD_NUMBER: _ClassVar[int]
    MORPHOLOGICAL_TYPE_FIELD_NUMBER: _ClassVar[int]
    PRIMARY_ORTHOGRAPHY_ID_FIELD_NUMBER: _ClassVar[int]
    id: int
    name: int
    kind: LanguageKind
    default_class_ids_start: int
    stress: bool
    tones: _containers.RepeatedScalarFieldContainer[int]
    length: bool
    stress_rule: StressRule
    word_order: WordOrder
    morphological_type: MorphologicalType
    primary_orthography_id: int
    def __init__(self, id: _Optional[int] = ..., name: _Optional[int] = ..., kind: _Optional[_Union[LanguageKind, str]] = ..., default_class_ids_start: _Optional[int] = ..., stress: _Optional[bool] = ..., tones: _Optional[_Iterable[int]] = ..., length: _Optional[bool] = ..., stress_rule: _Optional[_Union[StressRule, str]] = ..., word_order: _Optional[_Union[WordOrder, str]] = ..., morphological_type: _Optional[_Union[MorphologicalType, str]] = ..., primary_orthography_id: _Optional[int] = ...) -> None: ...

class LanguageTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Language]
    def __init__(self, records: _Optional[_Iterable[_Union[Language, _Mapping]]] = ...) -> None: ...

class Phoneme(_message.Message):
    __slots__ = ("id", "language_id", "symbol", "frequency")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    FREQUENCY_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    symbol: int
    frequency: float
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., symbol: _Optional[int] = ..., frequency: _Optional[float] = ...) -> None: ...

class PhonemeTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Phoneme]
    def __init__(self, records: _Optional[_Iterable[_Union[Phoneme, _Mapping]]] = ...) -> None: ...

class PhonemeClass(_message.Message):
    __slots__ = ("id", "language_id", "name", "default_key", "hand_edited", "phoneme_ids", "label")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_KEY_FIELD_NUMBER: _ClassVar[int]
    HAND_EDITED_FIELD_NUMBER: _ClassVar[int]
    PHONEME_IDS_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    name: int
    default_key: int
    hand_edited: bool
    phoneme_ids: _containers.RepeatedScalarFieldContainer[int]
    label: int
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., name: _Optional[int] = ..., default_key: _Optional[int] = ..., hand_edited: _Optional[bool] = ..., phoneme_ids: _Optional[_Iterable[int]] = ..., label: _Optional[int] = ...) -> None: ...

class PhonemeClassTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[PhonemeClass]
    def __init__(self, records: _Optional[_Iterable[_Union[PhonemeClass, _Mapping]]] = ...) -> None: ...

class Entry(_message.Message):
    __slots__ = ("id", "language_id", "form", "tag_ids", "part_of_speech_id", "morpheme_role", "affix_type", "morpheme_ids", "inflection_class_id", "derived_from_id", "derivation_rule_id", "infix_edge", "infix_class_id", "circumfix_split")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    FORM_FIELD_NUMBER: _ClassVar[int]
    TAG_IDS_FIELD_NUMBER: _ClassVar[int]
    PART_OF_SPEECH_ID_FIELD_NUMBER: _ClassVar[int]
    MORPHEME_ROLE_FIELD_NUMBER: _ClassVar[int]
    AFFIX_TYPE_FIELD_NUMBER: _ClassVar[int]
    MORPHEME_IDS_FIELD_NUMBER: _ClassVar[int]
    INFLECTION_CLASS_ID_FIELD_NUMBER: _ClassVar[int]
    DERIVED_FROM_ID_FIELD_NUMBER: _ClassVar[int]
    DERIVATION_RULE_ID_FIELD_NUMBER: _ClassVar[int]
    INFIX_EDGE_FIELD_NUMBER: _ClassVar[int]
    INFIX_CLASS_ID_FIELD_NUMBER: _ClassVar[int]
    CIRCUMFIX_SPLIT_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    form: _containers.RepeatedScalarFieldContainer[int]
    tag_ids: _containers.RepeatedScalarFieldContainer[int]
    part_of_speech_id: int
    morpheme_role: MorphemeRole
    affix_type: AffixType
    morpheme_ids: _containers.RepeatedScalarFieldContainer[int]
    inflection_class_id: int
    derived_from_id: int
    derivation_rule_id: int
    infix_edge: InfixEdge
    infix_class_id: int
    circumfix_split: int
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., form: _Optional[_Iterable[int]] = ..., tag_ids: _Optional[_Iterable[int]] = ..., part_of_speech_id: _Optional[int] = ..., morpheme_role: _Optional[_Union[MorphemeRole, str]] = ..., affix_type: _Optional[_Union[AffixType, str]] = ..., morpheme_ids: _Optional[_Iterable[int]] = ..., inflection_class_id: _Optional[int] = ..., derived_from_id: _Optional[int] = ..., derivation_rule_id: _Optional[int] = ..., infix_edge: _Optional[_Union[InfixEdge, str]] = ..., infix_class_id: _Optional[int] = ..., circumfix_split: _Optional[int] = ...) -> None: ...

class EntryTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Entry]
    def __init__(self, records: _Optional[_Iterable[_Union[Entry, _Mapping]]] = ...) -> None: ...

class Definition(_message.Message):
    __slots__ = ("id", "entry_id", "glosses", "position", "terms", "description", "concept_source", "concept_id")
    ID_FIELD_NUMBER: _ClassVar[int]
    ENTRY_ID_FIELD_NUMBER: _ClassVar[int]
    GLOSSES_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    TERMS_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    CONCEPT_SOURCE_FIELD_NUMBER: _ClassVar[int]
    CONCEPT_ID_FIELD_NUMBER: _ClassVar[int]
    id: int
    entry_id: int
    glosses: _containers.RepeatedScalarFieldContainer[int]
    position: int
    terms: _containers.RepeatedScalarFieldContainer[int]
    description: int
    concept_source: ConceptSource
    concept_id: int
    def __init__(self, id: _Optional[int] = ..., entry_id: _Optional[int] = ..., glosses: _Optional[_Iterable[int]] = ..., position: _Optional[int] = ..., terms: _Optional[_Iterable[int]] = ..., description: _Optional[int] = ..., concept_source: _Optional[_Union[ConceptSource, str]] = ..., concept_id: _Optional[int] = ...) -> None: ...

class DefinitionTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Definition]
    def __init__(self, records: _Optional[_Iterable[_Union[Definition, _Mapping]]] = ...) -> None: ...

class Tag(_message.Message):
    __slots__ = ("id", "name")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    id: int
    name: int
    def __init__(self, id: _Optional[int] = ..., name: _Optional[int] = ...) -> None: ...

class TagTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Tag]
    def __init__(self, records: _Optional[_Iterable[_Union[Tag, _Mapping]]] = ...) -> None: ...

class ContextSide(_message.Message):
    __slots__ = ("kind", "id", "symbol", "conditions")
    KIND_FIELD_NUMBER: _ClassVar[int]
    ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    CONDITIONS_FIELD_NUMBER: _ClassVar[int]
    kind: ContextKind
    id: int
    symbol: int
    conditions: SyllableConditions
    def __init__(self, kind: _Optional[_Union[ContextKind, str]] = ..., id: _Optional[int] = ..., symbol: _Optional[int] = ..., conditions: _Optional[_Union[SyllableConditions, _Mapping]] = ...) -> None: ...

class SyllableConditions(_message.Message):
    __slots__ = ("part", "stress", "length", "tone", "tone_test")
    PART_FIELD_NUMBER: _ClassVar[int]
    STRESS_FIELD_NUMBER: _ClassVar[int]
    LENGTH_FIELD_NUMBER: _ClassVar[int]
    TONE_FIELD_NUMBER: _ClassVar[int]
    TONE_TEST_FIELD_NUMBER: _ClassVar[int]
    part: int
    stress: Requirement
    length: Requirement
    tone: int
    tone_test: ToneTest
    def __init__(self, part: _Optional[int] = ..., stress: _Optional[_Union[Requirement, str]] = ..., length: _Optional[_Union[Requirement, str]] = ..., tone: _Optional[int] = ..., tone_test: _Optional[_Union[ToneTest, str]] = ...) -> None: ...

class SuprasegmentalEdit(_message.Message):
    __slots__ = ("stress", "length", "tone", "toneless")
    STRESS_FIELD_NUMBER: _ClassVar[int]
    LENGTH_FIELD_NUMBER: _ClassVar[int]
    TONE_FIELD_NUMBER: _ClassVar[int]
    TONELESS_FIELD_NUMBER: _ClassVar[int]
    stress: Requirement
    length: Requirement
    tone: int
    toneless: bool
    def __init__(self, stress: _Optional[_Union[Requirement, str]] = ..., length: _Optional[_Union[Requirement, str]] = ..., tone: _Optional[int] = ..., toneless: _Optional[bool] = ...) -> None: ...

class AllophoneRule(_message.Message):
    __slots__ = ("id", "language_id", "phoneme_id", "allophone", "before", "after")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    PHONEME_ID_FIELD_NUMBER: _ClassVar[int]
    ALLOPHONE_FIELD_NUMBER: _ClassVar[int]
    BEFORE_FIELD_NUMBER: _ClassVar[int]
    AFTER_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    phoneme_id: int
    allophone: int
    before: ContextSide
    after: ContextSide
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., phoneme_id: _Optional[int] = ..., allophone: _Optional[int] = ..., before: _Optional[_Union[ContextSide, _Mapping]] = ..., after: _Optional[_Union[ContextSide, _Mapping]] = ...) -> None: ...

class AllophoneRuleTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[AllophoneRule]
    def __init__(self, records: _Optional[_Iterable[_Union[AllophoneRule, _Mapping]]] = ...) -> None: ...

class SyllableStructure(_message.Message):
    __slots__ = ("id", "language_id", "notation", "long_positions")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    NOTATION_FIELD_NUMBER: _ClassVar[int]
    LONG_POSITIONS_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    notation: int
    long_positions: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., notation: _Optional[int] = ..., long_positions: _Optional[_Iterable[int]] = ...) -> None: ...

class SyllableStructureTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[SyllableStructure]
    def __init__(self, records: _Optional[_Iterable[_Union[SyllableStructure, _Mapping]]] = ...) -> None: ...

class PhonotacticConstraint(_message.Message):
    __slots__ = ("id", "language_id", "atoms", "atom_classes", "part", "position", "across_boundaries", "mode", "disabled", "target", "target_class", "target_part", "feature")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    ATOMS_FIELD_NUMBER: _ClassVar[int]
    ATOM_CLASSES_FIELD_NUMBER: _ClassVar[int]
    PART_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    ACROSS_BOUNDARIES_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    DISABLED_FIELD_NUMBER: _ClassVar[int]
    TARGET_FIELD_NUMBER: _ClassVar[int]
    TARGET_CLASS_FIELD_NUMBER: _ClassVar[int]
    TARGET_PART_FIELD_NUMBER: _ClassVar[int]
    FEATURE_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    atoms: _containers.RepeatedScalarFieldContainer[int]
    atom_classes: _containers.RepeatedScalarFieldContainer[bool]
    part: int
    position: int
    across_boundaries: bool
    mode: int
    disabled: bool
    target: int
    target_class: bool
    target_part: int
    feature: int
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., atoms: _Optional[_Iterable[int]] = ..., atom_classes: _Optional[_Iterable[bool]] = ..., part: _Optional[int] = ..., position: _Optional[int] = ..., across_boundaries: _Optional[bool] = ..., mode: _Optional[int] = ..., disabled: _Optional[bool] = ..., target: _Optional[int] = ..., target_class: _Optional[bool] = ..., target_part: _Optional[int] = ..., feature: _Optional[int] = ...) -> None: ...

class PhonotacticConstraintTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[PhonotacticConstraint]
    def __init__(self, records: _Optional[_Iterable[_Union[PhonotacticConstraint, _Mapping]]] = ...) -> None: ...

class PartOfSpeech(_message.Message):
    __slots__ = ("id", "language_id", "name")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    name: int
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., name: _Optional[int] = ...) -> None: ...

class PartOfSpeechTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[PartOfSpeech]
    def __init__(self, records: _Optional[_Iterable[_Union[PartOfSpeech, _Mapping]]] = ...) -> None: ...

class GrammaticalCategory(_message.Message):
    __slots__ = ("id", "language_id", "name", "part_of_speech_ids", "position")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    PART_OF_SPEECH_IDS_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    name: int
    part_of_speech_ids: _containers.RepeatedScalarFieldContainer[int]
    position: int
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., name: _Optional[int] = ..., part_of_speech_ids: _Optional[_Iterable[int]] = ..., position: _Optional[int] = ...) -> None: ...

class GrammaticalCategoryTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[GrammaticalCategory]
    def __init__(self, records: _Optional[_Iterable[_Union[GrammaticalCategory, _Mapping]]] = ...) -> None: ...

class CategoryValue(_message.Message):
    __slots__ = ("id", "category_id", "name", "abbreviation", "position")
    ID_FIELD_NUMBER: _ClassVar[int]
    CATEGORY_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    ABBREVIATION_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    id: int
    category_id: int
    name: int
    abbreviation: int
    position: int
    def __init__(self, id: _Optional[int] = ..., category_id: _Optional[int] = ..., name: _Optional[int] = ..., abbreviation: _Optional[int] = ..., position: _Optional[int] = ...) -> None: ...

class CategoryValueTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[CategoryValue]
    def __init__(self, records: _Optional[_Iterable[_Union[CategoryValue, _Mapping]]] = ...) -> None: ...

class InflectionClass(_message.Message):
    __slots__ = ("id", "part_of_speech_id", "name", "is_default")
    ID_FIELD_NUMBER: _ClassVar[int]
    PART_OF_SPEECH_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    IS_DEFAULT_FIELD_NUMBER: _ClassVar[int]
    id: int
    part_of_speech_id: int
    name: int
    is_default: bool
    def __init__(self, id: _Optional[int] = ..., part_of_speech_id: _Optional[int] = ..., name: _Optional[int] = ..., is_default: _Optional[bool] = ...) -> None: ...

class InflectionClassTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[InflectionClass]
    def __init__(self, records: _Optional[_Iterable[_Union[InflectionClass, _Mapping]]] = ...) -> None: ...

class InflectionRule(_message.Message):
    __slots__ = ("id", "inflection_class_id", "value_ids", "affix_id", "position", "condition_before", "condition_after", "action", "change_from", "change_to")
    ID_FIELD_NUMBER: _ClassVar[int]
    INFLECTION_CLASS_ID_FIELD_NUMBER: _ClassVar[int]
    VALUE_IDS_FIELD_NUMBER: _ClassVar[int]
    AFFIX_ID_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    CONDITION_BEFORE_FIELD_NUMBER: _ClassVar[int]
    CONDITION_AFTER_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    CHANGE_FROM_FIELD_NUMBER: _ClassVar[int]
    CHANGE_TO_FIELD_NUMBER: _ClassVar[int]
    id: int
    inflection_class_id: int
    value_ids: _containers.RepeatedScalarFieldContainer[int]
    affix_id: int
    position: int
    condition_before: ContextSide
    condition_after: ContextSide
    action: InflectionAction
    change_from: int
    change_to: int
    def __init__(self, id: _Optional[int] = ..., inflection_class_id: _Optional[int] = ..., value_ids: _Optional[_Iterable[int]] = ..., affix_id: _Optional[int] = ..., position: _Optional[int] = ..., condition_before: _Optional[_Union[ContextSide, _Mapping]] = ..., condition_after: _Optional[_Union[ContextSide, _Mapping]] = ..., action: _Optional[_Union[InflectionAction, str]] = ..., change_from: _Optional[int] = ..., change_to: _Optional[int] = ...) -> None: ...

class InflectionRuleTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[InflectionRule]
    def __init__(self, records: _Optional[_Iterable[_Union[InflectionRule, _Mapping]]] = ...) -> None: ...

class IrregularForm(_message.Message):
    __slots__ = ("id", "entry_id", "value_ids", "form", "origin", "suppletion_root_id")
    ID_FIELD_NUMBER: _ClassVar[int]
    ENTRY_ID_FIELD_NUMBER: _ClassVar[int]
    VALUE_IDS_FIELD_NUMBER: _ClassVar[int]
    FORM_FIELD_NUMBER: _ClassVar[int]
    ORIGIN_FIELD_NUMBER: _ClassVar[int]
    SUPPLETION_ROOT_ID_FIELD_NUMBER: _ClassVar[int]
    id: int
    entry_id: int
    value_ids: _containers.RepeatedScalarFieldContainer[int]
    form: _containers.RepeatedScalarFieldContainer[int]
    origin: IrregularOrigin
    suppletion_root_id: int
    def __init__(self, id: _Optional[int] = ..., entry_id: _Optional[int] = ..., value_ids: _Optional[_Iterable[int]] = ..., form: _Optional[_Iterable[int]] = ..., origin: _Optional[_Union[IrregularOrigin, str]] = ..., suppletion_root_id: _Optional[int] = ...) -> None: ...

class IrregularFormTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[IrregularForm]
    def __init__(self, records: _Optional[_Iterable[_Union[IrregularForm, _Mapping]]] = ...) -> None: ...

class DerivationRule(_message.Message):
    __slots__ = ("id", "source_part_of_speech_id", "target_part_of_speech_id", "affix_id", "condition_before", "condition_after", "action", "change_from", "change_to")
    ID_FIELD_NUMBER: _ClassVar[int]
    SOURCE_PART_OF_SPEECH_ID_FIELD_NUMBER: _ClassVar[int]
    TARGET_PART_OF_SPEECH_ID_FIELD_NUMBER: _ClassVar[int]
    AFFIX_ID_FIELD_NUMBER: _ClassVar[int]
    CONDITION_BEFORE_FIELD_NUMBER: _ClassVar[int]
    CONDITION_AFTER_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    CHANGE_FROM_FIELD_NUMBER: _ClassVar[int]
    CHANGE_TO_FIELD_NUMBER: _ClassVar[int]
    id: int
    source_part_of_speech_id: int
    target_part_of_speech_id: int
    affix_id: int
    condition_before: ContextSide
    condition_after: ContextSide
    action: InflectionAction
    change_from: int
    change_to: int
    def __init__(self, id: _Optional[int] = ..., source_part_of_speech_id: _Optional[int] = ..., target_part_of_speech_id: _Optional[int] = ..., affix_id: _Optional[int] = ..., condition_before: _Optional[_Union[ContextSide, _Mapping]] = ..., condition_after: _Optional[_Union[ContextSide, _Mapping]] = ..., action: _Optional[_Union[InflectionAction, str]] = ..., change_from: _Optional[int] = ..., change_to: _Optional[int] = ...) -> None: ...

class DerivationRuleTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[DerivationRule]
    def __init__(self, records: _Optional[_Iterable[_Union[DerivationRule, _Mapping]]] = ...) -> None: ...

class Descent(_message.Message):
    __slots__ = ("id", "parent_language_id", "daughter_language_id")
    ID_FIELD_NUMBER: _ClassVar[int]
    PARENT_LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    DAUGHTER_LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    id: int
    parent_language_id: int
    daughter_language_id: int
    def __init__(self, id: _Optional[int] = ..., parent_language_id: _Optional[int] = ..., daughter_language_id: _Optional[int] = ...) -> None: ...

class DescentTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Descent]
    def __init__(self, records: _Optional[_Iterable[_Union[Descent, _Mapping]]] = ...) -> None: ...

class Etymon(_message.Message):
    __slots__ = ("id", "entry_id", "kind", "earlier_entry_id", "descent_id", "position")
    ID_FIELD_NUMBER: _ClassVar[int]
    ENTRY_ID_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    EARLIER_ENTRY_ID_FIELD_NUMBER: _ClassVar[int]
    DESCENT_ID_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    id: int
    entry_id: int
    kind: EtymonKind
    earlier_entry_id: int
    descent_id: int
    position: int
    def __init__(self, id: _Optional[int] = ..., entry_id: _Optional[int] = ..., kind: _Optional[_Union[EtymonKind, str]] = ..., earlier_entry_id: _Optional[int] = ..., descent_id: _Optional[int] = ..., position: _Optional[int] = ...) -> None: ...

class EtymonTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Etymon]
    def __init__(self, records: _Optional[_Iterable[_Union[Etymon, _Mapping]]] = ...) -> None: ...

class LanguageChange(_message.Message):
    __slots__ = ("id", "descent_id", "position", "kind", "disabled", "name", "description", "scope", "scope_entry_ids", "scope_part_of_speech_ids", "scope_inflection_class_ids", "scope_tag_ids", "target", "replacement", "before", "after", "target_conditions", "suprasegmentals")
    ID_FIELD_NUMBER: _ClassVar[int]
    DESCENT_ID_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    DISABLED_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    SCOPE_ENTRY_IDS_FIELD_NUMBER: _ClassVar[int]
    SCOPE_PART_OF_SPEECH_IDS_FIELD_NUMBER: _ClassVar[int]
    SCOPE_INFLECTION_CLASS_IDS_FIELD_NUMBER: _ClassVar[int]
    SCOPE_TAG_IDS_FIELD_NUMBER: _ClassVar[int]
    TARGET_FIELD_NUMBER: _ClassVar[int]
    REPLACEMENT_FIELD_NUMBER: _ClassVar[int]
    BEFORE_FIELD_NUMBER: _ClassVar[int]
    AFTER_FIELD_NUMBER: _ClassVar[int]
    TARGET_CONDITIONS_FIELD_NUMBER: _ClassVar[int]
    SUPRASEGMENTALS_FIELD_NUMBER: _ClassVar[int]
    id: int
    descent_id: int
    position: int
    kind: ChangeKind
    disabled: bool
    name: int
    description: int
    scope: ScopeKind
    scope_entry_ids: _containers.RepeatedScalarFieldContainer[int]
    scope_part_of_speech_ids: _containers.RepeatedScalarFieldContainer[int]
    scope_inflection_class_ids: _containers.RepeatedScalarFieldContainer[int]
    scope_tag_ids: _containers.RepeatedScalarFieldContainer[int]
    target: _containers.RepeatedCompositeFieldContainer[ContextSide]
    replacement: _containers.RepeatedScalarFieldContainer[int]
    before: ContextSide
    after: ContextSide
    target_conditions: SyllableConditions
    suprasegmentals: SuprasegmentalEdit
    def __init__(self, id: _Optional[int] = ..., descent_id: _Optional[int] = ..., position: _Optional[int] = ..., kind: _Optional[_Union[ChangeKind, str]] = ..., disabled: _Optional[bool] = ..., name: _Optional[int] = ..., description: _Optional[int] = ..., scope: _Optional[_Union[ScopeKind, str]] = ..., scope_entry_ids: _Optional[_Iterable[int]] = ..., scope_part_of_speech_ids: _Optional[_Iterable[int]] = ..., scope_inflection_class_ids: _Optional[_Iterable[int]] = ..., scope_tag_ids: _Optional[_Iterable[int]] = ..., target: _Optional[_Iterable[_Union[ContextSide, _Mapping]]] = ..., replacement: _Optional[_Iterable[int]] = ..., before: _Optional[_Union[ContextSide, _Mapping]] = ..., after: _Optional[_Union[ContextSide, _Mapping]] = ..., target_conditions: _Optional[_Union[SyllableConditions, _Mapping]] = ..., suprasegmentals: _Optional[_Union[SuprasegmentalEdit, _Mapping]] = ...) -> None: ...

class LanguageChangeTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[LanguageChange]
    def __init__(self, records: _Optional[_Iterable[_Union[LanguageChange, _Mapping]]] = ...) -> None: ...

class Script(_message.Message):
    __slots__ = ("id", "name", "direction", "font", "x_height", "cap_height", "ascender", "descender", "export_font_name", "export_font_version_major", "export_font_version_minor")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    FONT_FIELD_NUMBER: _ClassVar[int]
    X_HEIGHT_FIELD_NUMBER: _ClassVar[int]
    CAP_HEIGHT_FIELD_NUMBER: _ClassVar[int]
    ASCENDER_FIELD_NUMBER: _ClassVar[int]
    DESCENDER_FIELD_NUMBER: _ClassVar[int]
    EXPORT_FONT_NAME_FIELD_NUMBER: _ClassVar[int]
    EXPORT_FONT_VERSION_MAJOR_FIELD_NUMBER: _ClassVar[int]
    EXPORT_FONT_VERSION_MINOR_FIELD_NUMBER: _ClassVar[int]
    id: int
    name: int
    direction: WritingDirection
    font: int
    x_height: int
    cap_height: int
    ascender: int
    descender: int
    export_font_name: int
    export_font_version_major: int
    export_font_version_minor: int
    def __init__(self, id: _Optional[int] = ..., name: _Optional[int] = ..., direction: _Optional[_Union[WritingDirection, str]] = ..., font: _Optional[int] = ..., x_height: _Optional[int] = ..., cap_height: _Optional[int] = ..., ascender: _Optional[int] = ..., descender: _Optional[int] = ..., export_font_name: _Optional[int] = ..., export_font_version_major: _Optional[int] = ..., export_font_version_minor: _Optional[int] = ...) -> None: ...

class ScriptTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Script]
    def __init__(self, records: _Optional[_Iterable[_Union[Script, _Mapping]]] = ...) -> None: ...

class Component(_message.Message):
    __slots__ = ("grapheme_id", "role", "placement", "x_offset", "y_offset", "x_scale", "y_scale")
    GRAPHEME_ID_FIELD_NUMBER: _ClassVar[int]
    ROLE_FIELD_NUMBER: _ClassVar[int]
    PLACEMENT_FIELD_NUMBER: _ClassVar[int]
    X_OFFSET_FIELD_NUMBER: _ClassVar[int]
    Y_OFFSET_FIELD_NUMBER: _ClassVar[int]
    X_SCALE_FIELD_NUMBER: _ClassVar[int]
    Y_SCALE_FIELD_NUMBER: _ClassVar[int]
    grapheme_id: int
    role: ComponentRole
    placement: ComponentPlacement
    x_offset: int
    y_offset: int
    x_scale: int
    y_scale: int
    def __init__(self, grapheme_id: _Optional[int] = ..., role: _Optional[_Union[ComponentRole, str]] = ..., placement: _Optional[_Union[ComponentPlacement, str]] = ..., x_offset: _Optional[int] = ..., y_offset: _Optional[int] = ..., x_scale: _Optional[int] = ..., y_scale: _Optional[int] = ...) -> None: ...

class Grapheme(_message.Message):
    __slots__ = ("id", "script_id", "name", "code_point", "position", "components")
    ID_FIELD_NUMBER: _ClassVar[int]
    SCRIPT_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    CODE_POINT_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    COMPONENTS_FIELD_NUMBER: _ClassVar[int]
    id: int
    script_id: int
    name: int
    code_point: int
    position: int
    components: _containers.RepeatedCompositeFieldContainer[Component]
    def __init__(self, id: _Optional[int] = ..., script_id: _Optional[int] = ..., name: _Optional[int] = ..., code_point: _Optional[int] = ..., position: _Optional[int] = ..., components: _Optional[_Iterable[_Union[Component, _Mapping]]] = ...) -> None: ...

class GraphemeTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Grapheme]
    def __init__(self, records: _Optional[_Iterable[_Union[Grapheme, _Mapping]]] = ...) -> None: ...

class GlyphContour(_message.Message):
    __slots__ = ("kinds", "deltas")
    KINDS_FIELD_NUMBER: _ClassVar[int]
    DELTAS_FIELD_NUMBER: _ClassVar[int]
    kinds: _containers.RepeatedScalarFieldContainer[GlyphPointKind]
    deltas: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, kinds: _Optional[_Iterable[_Union[GlyphPointKind, str]]] = ..., deltas: _Optional[_Iterable[int]] = ...) -> None: ...

class Glyph(_message.Message):
    __slots__ = ("id", "grapheme_id", "contours", "advance_width", "composed")
    ID_FIELD_NUMBER: _ClassVar[int]
    GRAPHEME_ID_FIELD_NUMBER: _ClassVar[int]
    CONTOURS_FIELD_NUMBER: _ClassVar[int]
    ADVANCE_WIDTH_FIELD_NUMBER: _ClassVar[int]
    COMPOSED_FIELD_NUMBER: _ClassVar[int]
    id: int
    grapheme_id: int
    contours: _containers.RepeatedCompositeFieldContainer[GlyphContour]
    advance_width: int
    composed: bool
    def __init__(self, id: _Optional[int] = ..., grapheme_id: _Optional[int] = ..., contours: _Optional[_Iterable[_Union[GlyphContour, _Mapping]]] = ..., advance_width: _Optional[int] = ..., composed: _Optional[bool] = ...) -> None: ...

class GlyphTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Glyph]
    def __init__(self, records: _Optional[_Iterable[_Union[Glyph, _Mapping]]] = ...) -> None: ...

class FreehandShape(_message.Message):
    __slots__ = ("deltas",)
    DELTAS_FIELD_NUMBER: _ClassVar[int]
    deltas: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, deltas: _Optional[_Iterable[int]] = ...) -> None: ...

class FreehandStroke(_message.Message):
    __slots__ = ("deltas", "width")
    DELTAS_FIELD_NUMBER: _ClassVar[int]
    WIDTH_FIELD_NUMBER: _ClassVar[int]
    deltas: _containers.RepeatedScalarFieldContainer[int]
    width: int
    def __init__(self, deltas: _Optional[_Iterable[int]] = ..., width: _Optional[int] = ...) -> None: ...

class FreehandDrawing(_message.Message):
    __slots__ = ("id", "smoothness", "shapes", "strokes", "stroke_contours")
    ID_FIELD_NUMBER: _ClassVar[int]
    SMOOTHNESS_FIELD_NUMBER: _ClassVar[int]
    SHAPES_FIELD_NUMBER: _ClassVar[int]
    STROKES_FIELD_NUMBER: _ClassVar[int]
    STROKE_CONTOURS_FIELD_NUMBER: _ClassVar[int]
    id: int
    smoothness: int
    shapes: _containers.RepeatedCompositeFieldContainer[FreehandShape]
    strokes: _containers.RepeatedCompositeFieldContainer[FreehandStroke]
    stroke_contours: int
    def __init__(self, id: _Optional[int] = ..., smoothness: _Optional[int] = ..., shapes: _Optional[_Iterable[_Union[FreehandShape, _Mapping]]] = ..., strokes: _Optional[_Iterable[_Union[FreehandStroke, _Mapping]]] = ..., stroke_contours: _Optional[int] = ...) -> None: ...

class FreehandDrawingTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[FreehandDrawing]
    def __init__(self, records: _Optional[_Iterable[_Union[FreehandDrawing, _Mapping]]] = ...) -> None: ...

class KeyMapping(_message.Message):
    __slots__ = ("key", "layer", "grapheme_id", "dead", "dead_key_results")
    KEY_FIELD_NUMBER: _ClassVar[int]
    LAYER_FIELD_NUMBER: _ClassVar[int]
    GRAPHEME_ID_FIELD_NUMBER: _ClassVar[int]
    DEAD_FIELD_NUMBER: _ClassVar[int]
    DEAD_KEY_RESULTS_FIELD_NUMBER: _ClassVar[int]
    key: int
    layer: KeyboardLayer
    grapheme_id: int
    dead: bool
    dead_key_results: _containers.RepeatedCompositeFieldContainer[DeadKeyResult]
    def __init__(self, key: _Optional[int] = ..., layer: _Optional[_Union[KeyboardLayer, str]] = ..., grapheme_id: _Optional[int] = ..., dead: _Optional[bool] = ..., dead_key_results: _Optional[_Iterable[_Union[DeadKeyResult, _Mapping]]] = ...) -> None: ...

class DeadKeyResult(_message.Message):
    __slots__ = ("key", "layer", "grapheme_id")
    KEY_FIELD_NUMBER: _ClassVar[int]
    LAYER_FIELD_NUMBER: _ClassVar[int]
    GRAPHEME_ID_FIELD_NUMBER: _ClassVar[int]
    key: int
    layer: KeyboardLayer
    grapheme_id: int
    def __init__(self, key: _Optional[int] = ..., layer: _Optional[_Union[KeyboardLayer, str]] = ..., grapheme_id: _Optional[int] = ...) -> None: ...

class KeyboardLayout(_message.Message):
    __slots__ = ("id", "name", "keys")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    KEYS_FIELD_NUMBER: _ClassVar[int]
    id: int
    name: int
    keys: _containers.RepeatedCompositeFieldContainer[KeyMapping]
    def __init__(self, id: _Optional[int] = ..., name: _Optional[int] = ..., keys: _Optional[_Iterable[_Union[KeyMapping, _Mapping]]] = ...) -> None: ...

class KeyboardLayoutTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[KeyboardLayout]
    def __init__(self, records: _Optional[_Iterable[_Union[KeyboardLayout, _Mapping]]] = ...) -> None: ...

class PunctuationMark(_message.Message):
    __slots__ = ("mark", "grapheme_ids")
    MARK_FIELD_NUMBER: _ClassVar[int]
    GRAPHEME_IDS_FIELD_NUMBER: _ClassVar[int]
    mark: int
    grapheme_ids: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, mark: _Optional[int] = ..., grapheme_ids: _Optional[_Iterable[int]] = ...) -> None: ...

class Orthography(_message.Message):
    __slots__ = ("id", "language_id", "name", "script_id", "writing_system_type", "position", "capitalization", "word_break", "separator_id", "punctuation")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    SCRIPT_ID_FIELD_NUMBER: _ClassVar[int]
    WRITING_SYSTEM_TYPE_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    CAPITALIZATION_FIELD_NUMBER: _ClassVar[int]
    WORD_BREAK_FIELD_NUMBER: _ClassVar[int]
    SEPARATOR_ID_FIELD_NUMBER: _ClassVar[int]
    PUNCTUATION_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    name: int
    script_id: int
    writing_system_type: WritingSystemType
    position: int
    capitalization: Capitalization
    word_break: WordBreak
    separator_id: int
    punctuation: _containers.RepeatedCompositeFieldContainer[PunctuationMark]
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., name: _Optional[int] = ..., script_id: _Optional[int] = ..., writing_system_type: _Optional[_Union[WritingSystemType, str]] = ..., position: _Optional[int] = ..., capitalization: _Optional[_Union[Capitalization, str]] = ..., word_break: _Optional[_Union[WordBreak, str]] = ..., separator_id: _Optional[int] = ..., punctuation: _Optional[_Iterable[_Union[PunctuationMark, _Mapping]]] = ...) -> None: ...

class OrthographyTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Orthography]
    def __init__(self, records: _Optional[_Iterable[_Union[Orthography, _Mapping]]] = ...) -> None: ...

class SpellingRule(_message.Message):
    __slots__ = ("id", "orthography_id", "phonemes", "grapheme_ids", "position", "context_before", "context_after", "unit")
    ID_FIELD_NUMBER: _ClassVar[int]
    ORTHOGRAPHY_ID_FIELD_NUMBER: _ClassVar[int]
    PHONEMES_FIELD_NUMBER: _ClassVar[int]
    GRAPHEME_IDS_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    CONTEXT_BEFORE_FIELD_NUMBER: _ClassVar[int]
    CONTEXT_AFTER_FIELD_NUMBER: _ClassVar[int]
    UNIT_FIELD_NUMBER: _ClassVar[int]
    id: int
    orthography_id: int
    phonemes: _containers.RepeatedScalarFieldContainer[int]
    grapheme_ids: _containers.RepeatedScalarFieldContainer[int]
    position: int
    context_before: ContextSide
    context_after: ContextSide
    unit: SpellingUnit
    def __init__(self, id: _Optional[int] = ..., orthography_id: _Optional[int] = ..., phonemes: _Optional[_Iterable[int]] = ..., grapheme_ids: _Optional[_Iterable[int]] = ..., position: _Optional[int] = ..., context_before: _Optional[_Union[ContextSide, _Mapping]] = ..., context_after: _Optional[_Union[ContextSide, _Mapping]] = ..., unit: _Optional[_Union[SpellingUnit, str]] = ...) -> None: ...

class SpellingRuleTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[SpellingRule]
    def __init__(self, records: _Optional[_Iterable[_Union[SpellingRule, _Mapping]]] = ...) -> None: ...

class EntrySpellingRule(_message.Message):
    __slots__ = ("id", "orthography_id", "entry_id", "grapheme_ids", "position")
    ID_FIELD_NUMBER: _ClassVar[int]
    ORTHOGRAPHY_ID_FIELD_NUMBER: _ClassVar[int]
    ENTRY_ID_FIELD_NUMBER: _ClassVar[int]
    GRAPHEME_IDS_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    id: int
    orthography_id: int
    entry_id: int
    grapheme_ids: _containers.RepeatedScalarFieldContainer[int]
    position: int
    def __init__(self, id: _Optional[int] = ..., orthography_id: _Optional[int] = ..., entry_id: _Optional[int] = ..., grapheme_ids: _Optional[_Iterable[int]] = ..., position: _Optional[int] = ...) -> None: ...

class EntrySpellingRuleTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[EntrySpellingRule]
    def __init__(self, records: _Optional[_Iterable[_Union[EntrySpellingRule, _Mapping]]] = ...) -> None: ...

class CompositionRule(_message.Message):
    __slots__ = ("id", "orthography_id", "placements", "position")
    ID_FIELD_NUMBER: _ClassVar[int]
    ORTHOGRAPHY_ID_FIELD_NUMBER: _ClassVar[int]
    PLACEMENTS_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    id: int
    orthography_id: int
    placements: _containers.RepeatedScalarFieldContainer[ComponentPlacement]
    position: int
    def __init__(self, id: _Optional[int] = ..., orthography_id: _Optional[int] = ..., placements: _Optional[_Iterable[_Union[ComponentPlacement, str]]] = ..., position: _Optional[int] = ...) -> None: ...

class CompositionRuleTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[CompositionRule]
    def __init__(self, records: _Optional[_Iterable[_Union[CompositionRule, _Mapping]]] = ...) -> None: ...

class Text(_message.Message):
    __slots__ = ("id", "language_id", "name", "position")
    ID_FIELD_NUMBER: _ClassVar[int]
    LANGUAGE_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    id: int
    language_id: int
    name: int
    position: int
    def __init__(self, id: _Optional[int] = ..., language_id: _Optional[int] = ..., name: _Optional[int] = ..., position: _Optional[int] = ...) -> None: ...

class TextTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Text]
    def __init__(self, records: _Optional[_Iterable[_Union[Text, _Mapping]]] = ...) -> None: ...

class WordToken(_message.Message):
    __slots__ = ("entry_id", "value_ids")
    ENTRY_ID_FIELD_NUMBER: _ClassVar[int]
    VALUE_IDS_FIELD_NUMBER: _ClassVar[int]
    entry_id: int
    value_ids: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, entry_id: _Optional[int] = ..., value_ids: _Optional[_Iterable[int]] = ...) -> None: ...

class SentenceToken(_message.Message):
    __slots__ = ("word", "punctuation", "unknown_word")
    WORD_FIELD_NUMBER: _ClassVar[int]
    PUNCTUATION_FIELD_NUMBER: _ClassVar[int]
    UNKNOWN_WORD_FIELD_NUMBER: _ClassVar[int]
    word: WordToken
    punctuation: int
    unknown_word: int
    def __init__(self, word: _Optional[_Union[WordToken, _Mapping]] = ..., punctuation: _Optional[int] = ..., unknown_word: _Optional[int] = ...) -> None: ...

class Sentence(_message.Message):
    __slots__ = ("id", "text_id", "tokens", "translation", "position")
    ID_FIELD_NUMBER: _ClassVar[int]
    TEXT_ID_FIELD_NUMBER: _ClassVar[int]
    TOKENS_FIELD_NUMBER: _ClassVar[int]
    TRANSLATION_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    id: int
    text_id: int
    tokens: _containers.RepeatedCompositeFieldContainer[SentenceToken]
    translation: int
    position: int
    def __init__(self, id: _Optional[int] = ..., text_id: _Optional[int] = ..., tokens: _Optional[_Iterable[_Union[SentenceToken, _Mapping]]] = ..., translation: _Optional[int] = ..., position: _Optional[int] = ...) -> None: ...

class SentenceTable(_message.Message):
    __slots__ = ("records",)
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    records: _containers.RepeatedCompositeFieldContainer[Sentence]
    def __init__(self, records: _Optional[_Iterable[_Union[Sentence, _Mapping]]] = ...) -> None: ...

class Patch(_message.Message):
    __slots__ = ("strings", "singles", "upserts", "deletes")
    STRINGS_FIELD_NUMBER: _ClassVar[int]
    SINGLES_FIELD_NUMBER: _ClassVar[int]
    UPSERTS_FIELD_NUMBER: _ClassVar[int]
    DELETES_FIELD_NUMBER: _ClassVar[int]
    strings: _containers.RepeatedScalarFieldContainer[str]
    singles: _containers.RepeatedCompositeFieldContainer[ChunkReplace]
    upserts: _containers.RepeatedCompositeFieldContainer[RecordUpsert]
    deletes: _containers.RepeatedCompositeFieldContainer[RecordDelete]
    def __init__(self, strings: _Optional[_Iterable[str]] = ..., singles: _Optional[_Iterable[_Union[ChunkReplace, _Mapping]]] = ..., upserts: _Optional[_Iterable[_Union[RecordUpsert, _Mapping]]] = ..., deletes: _Optional[_Iterable[_Union[RecordDelete, _Mapping]]] = ...) -> None: ...

class ChunkReplace(_message.Message):
    __slots__ = ("chunk_type", "message")
    CHUNK_TYPE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    chunk_type: int
    message: bytes
    def __init__(self, chunk_type: _Optional[int] = ..., message: _Optional[bytes] = ...) -> None: ...

class RecordUpsert(_message.Message):
    __slots__ = ("table", "record")
    TABLE_FIELD_NUMBER: _ClassVar[int]
    RECORD_FIELD_NUMBER: _ClassVar[int]
    table: int
    record: bytes
    def __init__(self, table: _Optional[int] = ..., record: _Optional[bytes] = ...) -> None: ...

class RecordDelete(_message.Message):
    __slots__ = ("table", "id")
    TABLE_FIELD_NUMBER: _ClassVar[int]
    ID_FIELD_NUMBER: _ClassVar[int]
    table: int
    id: int
    def __init__(self, table: _Optional[int] = ..., id: _Optional[int] = ...) -> None: ...
