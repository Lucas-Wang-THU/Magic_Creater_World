from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Meta(BaseModel):
    id: str
    name: str
    genre_tags: list[str] = Field(default_factory=list)
    creative_mode: str | None = Field(
        default=None,
        description="创作载体：novel | game | coc | dnd；与前端创作模式一致。",
    )
    version: int = 1
    updated_at: str = ""
    locale: str = "zh-CN"
    rules_profile: str | None = None

    @field_validator("updated_at", mode="before")
    @classmethod
    def default_updated(cls, v: str) -> str:
        return v or _utc_now_iso()


class GeographySection(BaseModel):
    """地理：总览在 summary；大陆/王国等可区分单元在 regions[]。

    每个 region 建议含 id、name、summary；可选 terrain、climate、notes、
    landmarks[]、resources[]、relations[]（target_id/type/notes）。
    顶层 landmarks/resources 为可选汇总或与旧档兼容，结构化同步优先写入各区域。
    """

    summary: str = ""
    regions: list[dict[str, Any]] = Field(default_factory=list)
    landmarks: list[str] = Field(default_factory=list)
    climate_notes: str = ""
    resources: list[str] = Field(default_factory=list)
    map_notes: str = ""


class SkillNode(BaseModel):
    """技能树节点：用于境界通用树或子类职业专属树。"""

    id: str
    name: str
    summary: str = ""
    description: str = ""
    prereq_ids: list[str] = Field(default_factory=list)
    branch: str = ""
    effect: str = ""
    cost: str = ""
    activation_rules: str = Field(
        default="",
        description="发动规则：作者书写。角色必须 100% 满足这些条件才能使用此技能。"
        "例如：'凝痕态激活时 + 雾蚀浓度≥中等 + 塑痕纹路完整无破损'。"
        "在涌现叙事中，CharacterAgent 会在决策前检查是否满足发动条件。",
    )


class SubclassPath(BaseModel):
    """同一境界下的子类职业（流派），带独立技能树。"""

    id: str
    name: str
    tagline: str = ""
    flavor: str = ""
    skill_tree: list[SkillNode] = Field(default_factory=list)
    profession_id: str = Field(
        default="",
        description="可选：与 power_system.profession_system 中本境对应条目的 ProfessionEntry.id 对齐，便于技能树流派引用职业设定。",
    )


class ProfessionEntry(BaseModel):
    """某一境界下的职业/流派定位（叙事与规则）；技能树 subclass_paths 可通过 profession_id 引用。"""

    id: str
    name: str
    tagline: str = ""
    flavor: str = ""
    exclusive_faction_id: str = Field(
        default="",
        description="若非空，表示该职业主要由该派系掌握、垄断或秘传；对应 factions.entities[].id。",
    )
    notes: str = ""


class TierProfessionBlock(BaseModel):
    """与 power_system.tiers 顺序对齐为佳：第 i 项对应第 i 个境界。"""

    tier_name: str = ""
    professions: list[ProfessionEntry] = Field(default_factory=list)


class ProfessionSystem(BaseModel):
    summary: str = ""
    design_notes: str = ""
    by_tier: list[TierProfessionBlock] = Field(
        default_factory=list,
        description="按境界分组的职业表；与 tiers[] 一一对应时 tier_name 建议与 tiers[i].name 一致。",
    )


class PowerTier(BaseModel):
    name: str
    description: str = ""
    typical_capabilities: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    activation_rules: str = Field(
        default="",
        description="本境界能力的发动规则：作者书写。角色必须 100% 满足才能使用该境界的能力。"
        "例如：'完成刻痕仪式 + 凝痕节点稳定 ≥ 3 天 + 雾蚀浓度 ≥ 中等'。"
        "此规则在涌现叙事中由 CharacterAgent 在决策前进行校验。",
    )
    skill_tree: list[SkillNode] = Field(
        default_factory=list,
        description="本境界通用技能树（与 subclass_paths 中树并存；节点 id 建议带境界前缀以免冲突）。",
    )
    subclass_paths: list[SubclassPath] = Field(
        default_factory=list,
        description="子类职业：每条有独立 skill_tree，体现流派差异。",
    )


class PowerSystem(BaseModel):
    summary: str = ""
    realm_design_notes: str = Field(
        default="",
        description="境界概述的设计说明：递进逻辑、命名规则、与叙事或其它力量体系的边界等。",
    )
    skill_tree_design_notes: str = Field(
        default="",
        description="境界技能树的设计说明：跨境界的节点命名、前置含义、通用树与子类流派树的关系等。",
    )
    profession_system: ProfessionSystem = Field(
        default_factory=ProfessionSystem,
        description="按境界划分的职业/流派体系；技能树 subclass_paths 可用 profession_id 引用其中条目。",
    )
    tiers: list[PowerTier] = Field(default_factory=list)


class AttributeStat(BaseModel):
    """通用人物属性维度（叙事或规则向均可）。"""

    id: str
    name: str
    abbreviation: str = ""
    intro: str = Field(
        default="",
        description="该维度单独简介（一句话或短段），用于看板展示与雷达旁提示；与 description 长说明区分。",
    )
    description: str = ""
    scale: str = ""
    typical_use: str = ""
    reference_percent: int = Field(
        default=55,
        ge=0,
        le=100,
        description="看板雷达上该维度的参照强度（世界常态/英雄基准等），0–100。",
    )
    radar_icon: str = Field(
        default="",
        description="雷达轴端 Material Symbols 图标名（ligature，如 fitness_center）；空则按 id/name 启发式匹配。",
    )


class TierAttributeAverage(BaseModel):
    """某一境界在通用人物属性各维度上的「普通人物」平均刻度，与 stats[].id 对齐。"""

    tier_name: str = Field(
        default="",
        description="建议与 power_system.tiers[].name 一致，便于读者对照境界表。",
    )
    averages: dict[str, int] = Field(
        default_factory=dict,
        description="stat id → 0–100；前端雷达上缺键的轴按 0；与 stats.id 无一能对齐则不绘制该境。",
    )

    @field_validator("averages", mode="before")
    @classmethod
    def _clamp_averages(cls, v: object) -> dict[str, int]:
        if not isinstance(v, dict):
            return {}
        out: dict[str, int] = {}
        for k, raw in v.items():
            key = str(k).strip()
            if not key:
                continue
            try:
                n = int(round(float(raw)))
            except (TypeError, ValueError):
                continue
            out[key] = max(0, min(100, n))
        return out


class AttributeSystem(BaseModel):
    summary: str = ""
    design_notes: str = ""
    stats: list[AttributeStat] = Field(default_factory=list)
    tier_average_profiles: list[TierAttributeAverage] = Field(
        default_factory=list,
        description="各境界在本属性体系下的平均人物雷达；与 power_system 各境名称对应为佳。",
    )


class ItemGrade(BaseModel):
    name: str
    rarity_narrative: str = ""
    typical_effects: str = ""
    binding_rules: str = ""
    examples: list[str] = Field(default_factory=list)


class ItemQualitySystem(BaseModel):
    summary: str = ""
    grades: list[ItemGrade] = Field(default_factory=list)


RelationType = Literal["ally", "enemy", "neutral", "complex"]


class FactionRelation(BaseModel):
    target_id: str
    type: RelationType
    notes: str = ""


class FactionEntity(BaseModel):
    id: str
    name: str
    goals: str = ""
    territory: str = ""
    key_figures: list[str] = Field(default_factory=list)
    relations: list[FactionRelation] = Field(default_factory=list)


class FactionsSection(BaseModel):
    summary: str = ""
    entities: list[FactionEntity] = Field(default_factory=list)


class HistoryEvent(BaseModel):
    when: str = ""
    title: str = ""
    summary: str = ""
    consequences: list[str] = Field(default_factory=list)
    linked_faction_ids: list[str] = Field(default_factory=list)


class HistorySection(BaseModel):
    summary: str = ""
    events: list[HistoryEvent] = Field(default_factory=list)


class EconomySection(BaseModel):
    """经济与流通：货币、市场、商路与贸易品；引用 geography.regions、factions.entities 的 id。"""

    summary: str = ""
    design_notes: str = ""
    currencies: list[dict[str, Any]] = Field(
        default_factory=list,
        description="货币或等价物：id、name；可选 symbol、issuer_faction_id、exchange_notes。",
    )
    markets: list[dict[str, Any]] = Field(
        default_factory=list,
        description="市场层级：id、name；可选 summary、linked_region_ids[]、dominant_faction_ids[]、notes。",
    )
    trade_routes: list[dict[str, Any]] = Field(
        default_factory=list,
        description="商路：id、name、from_region_id、to_region_id；可选 summary、goods_notes、controlling_faction_ids[]、notes。",
    )
    trade_goods: list[dict[str, Any]] = Field(
        default_factory=list,
        description="战略/奢侈/违禁等：id、name；可选 category、summary、notes。",
    )
    labor_notes: str = ""
    taxation_notes: str = ""
    volatility_notes: str = ""


CultureKind = Literal["culture", "religion", "syncretic"]


class CultureRelation(BaseModel):
    target_id: str
    type: str = "influence"
    notes: str = ""


class CultureEntity(BaseModel):
    id: str
    name: str
    kind: CultureKind = "culture"
    summary: str = ""
    tenets: str = ""
    practices: str = ""
    sacred_sites: list[str] = Field(default_factory=list)
    key_figures: list[str] = Field(default_factory=list)
    relations: list[CultureRelation] = Field(default_factory=list)


class CulturesSection(BaseModel):
    summary: str = ""
    entities: list[CultureEntity] = Field(default_factory=list)


class CharactersSection(BaseModel):
    """人物卡司：与派系、地理、历史对齐；entities 为角色条目，relations 为角色间有向边。"""

    summary: str = ""
    design_notes: str = ""
    entities: list[dict[str, Any]] = Field(
        default_factory=list,
        description="每项建议 id、name、aliases[]、cast_role（protagonist_core|supporting_major|supporting_minor|antagonist|background）、"
        "faction_ids[]（factions.entities[].id）、home_region_id（geography.regions[].id）、one_line_hook、notes、notable_skills[]（叙事向人物特长/技能短句，非境界 skill_tree）。",
    )
    relations: list[dict[str, Any]] = Field(
        default_factory=list,
        description="人物关系边：source_id、target_id（均为 characters.entities[].id）、relation_type（如 ally/rival/family/debt/secret）、"
        "visibility（如 reader|author_only）、notes。",
    )


class EcologySection(BaseModel):
    """生态：依地理与人物属性维度推演生境、物种与遭遇话术（与 geography / attribute_system 对齐引用）。"""

    summary: str = ""
    design_notes: str = ""
    biomes: list[dict[str, Any]] = Field(
        default_factory=list,
        description="生境群落：每项建议 id、name、summary、linked_region_ids[]（geography.regions[].id）、climate_habitat 等。",
    )
    species: list[dict[str, Any]] = Field(
        default_factory=list,
        description="代表性物种或群落：每项建议 id、name、biome_id、traits[]、notable_skills[]（叙事或规则向技能/行为）、encounter_dialogue（遭遇台词/环境旁白）、danger_notes。",
    )


StoryPerson = Literal["first_person", "third_person_limited", "third_person_omniscient"]
StoryChapterStatus = Literal["planned", "outline", "drafting", "revising", "locked", "done", "archived"]
StoryForeshadowStatus = Literal["open", "partial", "resolved"]


class ChapterSummaryCard(BaseModel):
    """章节收尾自动摘要——用于下一章上下文注入，替代原文截断。"""

    chapter_id: str = ""
    title: str = ""
    main_events: str = Field(default="", description="本章主要事件概述（200 字以内）")
    character_state_changes: list[dict[str, str]] = Field(
        default_factory=list,
        description="各角色状态变化：{char_id, name, location_before, location_after, "
        "emotion_before, emotion_after, new_items, goal_change}",
    )
    foreshadowing_planted: list[str] = Field(default_factory=list, description="本章新埋设的伏笔 id 列表")
    foreshadowing_resolved: list[str] = Field(default_factory=list, description="本章回收的伏笔 id 列表")
    ending_hook: str = Field(default="", description="结尾钩子（本章结束时未解决的悬念，下一章需承接）")
    ending_excerpt: str = Field(default="", description="本章结尾原文回声（约400字，由程序从正文末尾规则截取，非 LLM 生成）")


class CharacterRuntimeState(BaseModel):
    """角色运行时状态——追踪角色在叙事中的当前位置、情绪、目标等动态信息。"""

    current_location: str = Field(default="", description="角色当前所在地点")
    current_goal: str = Field(default="", description="角色当前目标")
    emotional_state: str = Field(default="", description="角色当前情绪状态")
    inventory_changes: list[str] = Field(default_factory=list, description="最近获得的物品/能力")
    relationship_updates: dict[str, str] = Field(
        default_factory=dict, description="与其他角色的关系变化：char_id → 变化描述"
    )
    last_updated_chapter: str = Field(default="", description="最后更新此状态的章节 id")


# ── Layer 3: Narrative KG ──────────────────────────────────────────

class CharacterStateSnapshot(BaseModel):
    """KG 中的角色状态快照——每章一个切片。"""
    chapter_id: str = ""
    location: str = ""
    emotion: str = ""
    goal: str = ""


class KGEntity(BaseModel):
    """KG 实体：角色或关键物品。"""
    entity_id: str = ""
    entity_type: Literal["character", "item"] = "character"
    name: str = ""
    # character fields
    states: list[CharacterStateSnapshot] = Field(default_factory=list)
    # item fields
    item_status: Literal["active", "lost", "destroyed", "damaged", "broken", "stolen", "unknown"] = "active"
    possessed_by: str = ""
    last_seen_chapter: str = ""


class KGEvent(BaseModel):
    """KG 事件：章节中的关键叙事事件。"""
    event_id: str = ""
    chapter_id: str = ""
    event_type: str = ""  # revelation, battle, death, betrayal, alliance, discovery, ...
    summary: str = ""
    participants: list[str] = Field(default_factory=list)  # entity_ids
    location: str = ""
    consequences: list[str] = Field(default_factory=list)


class NarrativeKG(BaseModel):
    """轻量事件-实体-时间三元组知识图谱。"""
    entities: list[KGEntity] = Field(default_factory=list)
    events: list[KGEvent] = Field(default_factory=list)
    foreshadowing_ids: list[str] = Field(default_factory=list)
    last_updated_chapter: str = ""


# ── Layer 3: Consistency Checker ───────────────────────────────────

class ConsistencyIssue(BaseModel):
    """一致性审校发现的单个问题。"""
    issue_id: str = ""
    category: Literal[
        "position", "personality", "item_state",
        "pov", "foreshadowing", "emotional_continuity", "timeline",
    ] = "position"
    severity: Literal["critical", "warning", "info"] = "warning"
    description: str = ""
    excerpt: str = ""
    suggestion: str = ""


class ConsistencyReport(BaseModel):
    """单章一致性审校报告。"""
    chapter_id: str = ""
    checked_at: str = ""
    total_issues: int = 0
    issues: list[ConsistencyIssue] = Field(default_factory=list)
    verdict: Literal["clean", "minor_issues", "needs_review"] = "clean"


# ── Layer 3: Sentiment Tracker ──────────────────────────────────────

class SentimentSegment(BaseModel):
    """单段情感标注。"""
    segment_index: int = 0
    label: str = ""  # "开篇"/"中段"/"高潮"/"尾声"
    tone: Literal["positive", "negative", "tense", "calm", "mixed"] = "mixed"
    intensity: int = Field(default=5, ge=1, le=10)
    summary: str = ""


class SentimentLog(BaseModel):
    """单章情感弧线日志。"""
    chapter_id: str = ""
    title: str = ""
    segments: list[SentimentSegment] = Field(default_factory=list)
    overall_tone: str = ""
    ending_tone: str = ""
    transition_from_prev: Literal[
        "smooth", "abrupt", "intentional_contrast", "first_chapter"
    ] = "first_chapter"
    analyzed_at: str = ""


# ── 角色认知/知识系统 ─────────────────────────────────────────────

class CharacterKnowledgeEntry(BaseModel):
    """单条知识——某个角色知道某件事。"""
    knowledge_id: str = ""  # "know_traitor_identity"
    character_id: str = ""  # 谁知道
    topic: str = ""  # "芬恩是叛徒" / "翠绿议会的真正起源"
    category: Literal[
        "secret", "personal_history", "world_lore",
        "plan", "suspicion", "misunderstanding",
    ] = "secret"
    certainty: Literal[
        "knows_for_sure", "strongly_suspects",
        "vaguely_senses", "believes_wrongly",
    ] = "knows_for_sure"
    source_chapter: str = ""  # 从哪章获得此知识
    source_detail: str = ""  # 如何获得的："偷听了议会对话"
    shared_with: list[dict] = Field(default_factory=list)
    # [{"character_id": "char_b", "chapter": "ch_5", "method": "主动告知"}]
    is_still_true: bool = True
    notes: str = ""


class CharacterKnowledgeGraph(BaseModel):
    """全局角色知识图谱。"""
    entries: list[CharacterKnowledgeEntry] = Field(default_factory=list)


# ── P1: 角色决策日志 ──────────────────────────────────────────

class CharacterDecision(BaseModel):
    """角色的关键决策及其后果链。"""
    decision_id: str = ""
    character_id: str = ""
    chapter: str = ""
    summary: str = ""  # "艾拉选择不救NPC莫里斯，以获取翠绿议会的关键情报"
    decision_type: Literal[
        "moral_choice", "trust_decision", "strategic_choice",
        "self_revelation", "relationship_choice", "sacrifice",
    ] = "moral_choice"
    options_considered: list[str] = Field(default_factory=list)
    option_chosen: str = ""
    stated_reason: str = ""
    actual_reason: str = ""
    immediate_consequences: list[str] = Field(default_factory=list)
    long_term_consequences: list[dict] = Field(default_factory=list)
    reflections: list[dict] = Field(default_factory=list)
    outcome_verdict: Literal[
        "pending", "proved_right", "proved_wrong", "ambiguous", "irrelevant",
    ] = "pending"


# ── 文学呼吸感 Phase 1: 角色语言风格档案 ──────────────────────────

class CharacterSpeechProfile(BaseModel):
    """角色语言风格档案——让每个角色说话方式不同。"""

    model_config = ConfigDict(populate_by_name=True)

    avg_sentence_length: Literal["short", "medium", "long", "mixed"] = "mixed"
    verbosity: Literal["terse", "normal", "verbose"] = "normal"
    verbal_tics: list[str] = Field(default_factory=list)
    filler_words: list[str] = Field(default_factory=list)
    emotional_expression: Literal["direct", "indirect", "suppressed", "explosive", "sarcastic"] = "direct"
    confrontation_style: Literal["faces_it", "deflects", "withdraws", "escalates"] = "faces_it"
    avoidance_topics: list[str] = Field(default_factory=list)
    silence_meaning: str = ""
    address_patterns: dict[str, str] = Field(default_factory=dict)
    under_stress: str = ""
    language_register: str = Field(default="", alias="register", description="语域/词汇层级，如街头、学院、官僚、古雅。")
    rhythm: str = Field(default="", description="说话节奏，如停顿多、快问快答、先绕后刺。")
    metaphor_source: str = Field(default="", description="常用比喻来源，如海、机械、宗教、病理。")
    address_self: str = Field(default="", description="自称。")
    signature_phrases: list[str] = Field(default_factory=list)
    taboo_words: list[str] = Field(default_factory=list)
    voice_notes: str = ""


# ── Phase 1: 情绪后遗症 ─────────────────────────────────────────

class EmotionalAftermath(BaseModel):
    """重大事件后角色的持续性心理/生理后遗症。"""
    aftermath_id: str = ""
    character_id: str = ""
    source_event: str = ""
    source_chapter: str = ""
    symptoms: list[str] = Field(default_factory=list)
    intensity: int = Field(default=5, ge=1, le=10)
    trigger_conditions: list[str] = Field(default_factory=list)
    peak_chapter: str = ""
    current_status: Literal["active", "dormant", "resolved", "became_trait"] = "active"
    decay_rate: float = 0.3


# ── P1: 角色身体状况追踪 ──────────────────────────────────────

class CharacterPhysicalState(BaseModel):
    """角色身体状况 — 身体承载叙事历史。"""
    character_id: str = ""
    active_injuries: list[dict] = Field(default_factory=list)
    permanent_marks: list[dict] = Field(default_factory=list)
    chronic_conditions: list[dict] = Field(default_factory=list)
    fatigue_level: Literal["rested", "tired", "exhausted", "collapse_imminent"] = "rested"
    general_condition: str = ""
    last_updated_chapter: str = ""


# ── Phase 2: 人性缺陷 ─────────────────────────────────────────

class CharacterFlaw(BaseModel):
    """角色人性缺陷——不只是标签，而是会真实伤害关系的人格问题"""
    flaw_id: str = ""
    name: str = ""
    category: Literal["emotional", "cognitive", "behavioral", "relational", "moral"] = "emotional"
    severity: Literal["mild", "moderate", "severe"] = "moderate"
    description: str = ""
    damages_caused: list[dict] = Field(default_factory=list)
    self_awareness: Literal["unaware", "beginning_to_see", "struggling", "accepted"] = "unaware"
    triggers: list[str] = Field(default_factory=list)
    arc_status: Literal["worsening", "stable", "slowly_improving"] = "stable"


# ── Narrative State Engine: Mystery Manager ─────────────────────

class MysteryTracker(BaseModel):
    """核心谜题生命周期管理。"""
    mystery_id: str = ""
    title: str = ""
    status: Literal["active", "dormant", "revealed", "resolved"] = "active"
    introduced_chapter: str = ""
    last_touched_chapter: str = ""
    reader_knowledge: Literal["none", "hint", "partial", "misleading", "clear"] = "none"
    protagonist_knowledge: Literal["none", "hint", "partial", "wrong", "clear"] = "none"
    truth: str = ""
    planned_reveal_chapter: str = ""
    related_entities: list[str] = Field(default_factory=list)
    related_foreshadows: list[str] = Field(default_factory=list)
    next_action: Literal["seed", "reinforce", "mislead", "reveal_part", "reveal_full", "pause"] = "seed"
    salience: float = Field(default=0.5, ge=0.0, le=1.0)


# ── Narrative State Engine: Character Arc ────────────────────────

class CharacterArc(BaseModel):
    """角色长期成长曲线。"""
    character_id: str = ""
    current_arc: str = ""
    arc_stage: Literal["denial", "pressure", "rupture", "choice", "transformation"] = "denial"
    core_desire: str = ""
    core_fear: str = ""
    core_flaw: str = ""
    beliefs: list[dict] = Field(default_factory=list)
    relationship_arcs: dict[str, str] = Field(default_factory=dict)
    next_pressure: str = ""
    last_updated_chapter: str = ""


# ── Narrative State Engine: Reader Memory ─────────────────────────

class ReaderMemoryEntry(BaseModel):
    """模拟读者记忆中的概念。"""
    concept: str = ""
    type: Literal["mystery", "character", "item", "faction", "location", "rule"] = "mystery"
    first_seen: int = 0
    last_seen: int = 0
    mention_count: int = 0
    reader_salience: float = Field(default=0.5, ge=0.0, le=1.0)
    confusion_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    needs_refresh: bool = False
    refresh_strategy: str = ""


# ── 角色失控机制 ────────────────────────────────────────────

class BreakEvent(BaseModel):
    """角色失控事件——在压力下暂时脱离正常人格模式"""
    break_id: str = ""
    character_id: str = ""
    chapter: str = ""
    trigger_type: Literal["accumulated_pressure", "witness_trauma", "flaw_exploited",
                          "loss_of_control", "betrayal", "moral_dilemma_collapse",
                          "identity_threat"] = "accumulated_pressure"
    break_type: Literal["emotional_explosion", "cold_cruelty", "reckless_action",
                        "withdrawal_shutdown", "self_destructive", "confession_dump",
                        "regression"] = "emotional_explosion"
    trigger_context: str = ""
    affected_characters: list[dict] = Field(default_factory=list)
    witnesses: list[str] = Field(default_factory=list)
    aftermath_attitude: Literal["ashamed", "defensive", "numb", "doesnt_remember",
                                 "justifies_it"] = "ashamed"
    repair_attempted: bool = False
    repair_type: Literal["none_yet", "apology", "action", "avoidance", "confrontation"] = "none_yet"
    relationship_recovery_pct: int = Field(default=0, ge=0, le=100)


class CharacterPressure(BaseModel):
    """角色动态压力值追踪"""
    character_id: str = ""
    current_pressure: int = Field(default=0, ge=0, le=100)
    break_threshold: int = Field(default=75, ge=40, le=95)
    pressure_factors: list[dict] = Field(default_factory=list)
    last_break_chapter: str = ""
    cooldown_chapters: int = 3
    last_updated_chapter: str = ""


# ── Phase 2: 微观习惯 ─────────────────────────────────────────

class CharacterMicroHabit(BaseModel):
    """角色的微观习惯——让角色存在的细节"""
    habit_id: str = ""
    character_id: str = ""
    habit: str = ""
    category: Literal["physical", "behavioral", "preference", "memory_anchor", "relationship_detail"] = "physical"
    visibility: Literal["subtle", "noticeable", "signature"] = "subtle"
    first_shown_chapter: str = ""
    callback_chapters: list[str] = Field(default_factory=list)
    known_by_characters: list[str] = Field(default_factory=list)
    emotional_weight: str = ""


class SmallMemory(BaseModel):
    """角色之间的小尺度情感记忆"""
    character_id: str = ""
    about_char_id: str = ""
    memory: str = ""
    category: Literal["first_impression", "small_kindness", "argument", "shared_silence", "noticed_detail"] = "small_kindness"
    chapter: str = ""
    callback_count: int = 0


# ── P2: 角色个人时间线 ──────────────────────────────────────────

class PersonalTimelineEvent(BaseModel):
    """角色个人时间线上的事件。"""
    event_id: str = ""
    character_id: str = ""
    chapter: str = ""  # 发生在哪个章节期间
    relative_timing: str = ""  # "ch_2 开始前" / "ch_3 中间" / "ch_4 结束后"
    event: str = ""  # "格罗姆在出发前独自去了一趟旧神殿"
    known_by: list[str] = Field(default_factory=list)  # 哪些角色知道此事件
    significance: str = ""  # 对角色弧光的意义
    linked_events: list[str] = Field(default_factory=list)  # 关联的主时间线事件id


class CharacterPersonalTimeline(BaseModel):
    """某个角色的完整个人时间线。"""
    character_id: str = ""
    events: list[PersonalTimelineEvent] = Field(default_factory=list)


class StoryNarrator(BaseModel):
    character_id: str = Field(default="", description="对齐 characters.entities[].id，空表示不绑定 POV 角色。")
    person: StoryPerson = "third_person_limited"
    voice_notes: str = ""


class StoryWritingDefaults(BaseModel):
    attach_prev_chapters: int = Field(default=3, ge=0, le=5)
    include_world_md: bool = False
    include_macro_outline: bool = True
    include_chapter_beats: bool = True
    # Layer 3 toggles
    enable_narrative_kg: bool = True
    enable_consistency_check: bool = True
    enable_sentiment_track: bool = True
    # Layer 4: Polisher
    enable_polisher: bool = True
    polish_max_rounds: int = Field(default=2, ge=1, le=3, description="审校↔润色最大循环轮数")
    # Knowledge system
    enable_knowledge_track: bool = True
    # P1: Decision tracking
    enable_decision_track: bool = True
    # P1: Physical state tracking
    enable_physical_state_track: bool = True
    # P2: Personal timeline tracking
    enable_personal_timeline_track: bool = True
    # Phase 1: Literary aliveness
    enable_speech_profile: bool = True
    enable_aftermath_track: bool = True
    # Phase 2: Literary aliveness
    enable_breathing_room: bool = True
    enable_epic_density_check: bool = True
    enable_flaw_track: bool = True
    enable_micro_habit_track: bool = True
    # Narrative State Engine
    enable_mystery_manager: bool = True
    enable_character_arc_engine: bool = True
    enable_reader_memory: bool = True
    enable_narrative_state_injection: bool = True
    # P1: Scene-level chunked generation
    enable_scene_chunking: bool = True
    # P2: Unified post-processing extractors (3 calls instead of 12+)
    enable_unified_extractors: bool = True
    enable_break_mechanism: bool = True
    # 章节间连续性：写前位置/转场规则预检（默认路径）
    enable_continuity_precheck: bool = True
    # 文风增强：叙事张力与人物魅力正面指导
    enable_tension_style: bool = True
    # 章节目标字数：章节未单独设置时的全局默认（0=不限制）
    default_target_word_count: int = Field(default=4000, ge=0)
    # RAG 检索返回的相关片段数量
    rag_top_k: int = Field(default=5, ge=1, le=20)
    enable_character_agents: bool = False  # 角色 Agent 涌现叙事
    agent_max_rounds: int = Field(default=4, ge=1, le=8)  # 每场景最大互动轮数
    # 网文风格与面板模板（可选）
    enable_webnovel_style: bool = Field(default=True, description="启用网文爽点节奏与网络化表达")
    enable_panel_template: bool = Field(default=False, description="启用人物/系统面板统一模板")


class StoryOutlineMacro(BaseModel):
    file: str = "story/macro_outline.md"
    updated_at: str = ""


class StoryChapter(BaseModel):
    id: str
    order: int = 1
    title: str = ""
    status: StoryChapterStatus = "planned"
    beat_file: str = ""
    manuscript_file: str = ""
    word_count: int = 0
    target_word_count: int = Field(default=0, ge=0, description="目标字数（0=不限制）")
    reader_synopsis: str = ""
    author_notes: str = ""
    summary_card: ChapterSummaryCard | None = Field(default=None, description="本章收尾摘要卡片")
    prev_summary: str = Field(default="", description="为下一章/本章生成的前情摘要（前面章节的浓缩上下文）")
    consistency_report: ConsistencyReport | None = Field(default=None, description="一致性审校报告")
    sentiment_log: SentimentLog | None = Field(default=None, description="情感弧线日志")
    # Layer 4: Polisher
    polished_file: str = ""
    polish_rounds: int = Field(default=0, description="实际执行的审校↔润色轮数")
    polish_issue_tracking: dict | None = Field(default=None, description="跨轮 issue 追踪记录")


class StoryForeshadowing(BaseModel):
    id: str
    label: str = ""
    planted_chapter_id: str = ""
    payoff_chapter_id: str = ""
    reader_known: bool = False
    status: StoryForeshadowStatus = "open"
    notes: str = ""


class StorySection(BaseModel):
    """情节：粗纲/细纲/文稿索引；正文存 worlds/<id>/story/ 下 Markdown 文件。"""

    summary: str = ""
    design_notes: str = ""
    unit_label: str = Field(
        default="",
        description="章/章节/跑团会话等；空时由 meta.creative_mode 推导。",
    )
    target_units: int | None = None
    narrator: StoryNarrator = Field(default_factory=StoryNarrator)
    writing_defaults: StoryWritingDefaults = Field(default_factory=StoryWritingDefaults)
    outline_macro: StoryOutlineMacro = Field(default_factory=StoryOutlineMacro)
    chapters: list[StoryChapter] = Field(default_factory=list)
    foreshadowing: list[StoryForeshadowing] = Field(default_factory=list)
    narrative_kg: NarrativeKG = Field(default_factory=NarrativeKG)


class World(BaseModel):
    meta: Meta
    geography: GeographySection = Field(default_factory=GeographySection)
    ecology: EcologySection = Field(default_factory=EcologySection)
    power_system: PowerSystem = Field(default_factory=PowerSystem)
    item_quality_system: ItemQualitySystem = Field(default_factory=ItemQualitySystem)
    attribute_system: AttributeSystem = Field(default_factory=AttributeSystem)
    factions: FactionsSection = Field(default_factory=FactionsSection)
    cultures: CulturesSection = Field(default_factory=CulturesSection)
    characters: CharactersSection = Field(default_factory=CharactersSection)
    history: HistorySection = Field(default_factory=HistorySection)
    economy: EconomySection = Field(default_factory=EconomySection)
    story: StorySection = Field(default_factory=StorySection)
    character_knowledge: CharacterKnowledgeGraph = Field(default_factory=CharacterKnowledgeGraph)
    character_decisions: list[CharacterDecision] = Field(default_factory=list)
    character_physical_states: list[CharacterPhysicalState] = Field(default_factory=list)
    character_personal_timelines: list[CharacterPersonalTimeline] = Field(default_factory=list)
    character_aftermaths: list[EmotionalAftermath] = Field(default_factory=list)
    character_flaws: list[CharacterFlaw] = Field(default_factory=list)
    character_micro_habits: list[CharacterMicroHabit] = Field(default_factory=list)
    character_small_memories: list[SmallMemory] = Field(default_factory=list)
    narrative_mysteries: list[MysteryTracker] = Field(default_factory=list)
    character_arcs: list[CharacterArc] = Field(default_factory=list)
    reader_memory: list[ReaderMemoryEntry] = Field(default_factory=list)
    character_pressures: list[CharacterPressure] = Field(default_factory=list)
    break_events: list[BreakEvent] = Field(default_factory=list)

    def bump_version(self) -> None:
        self.meta.version = int(self.meta.version) + 1
        self.meta.updated_at = _utc_now_iso()
