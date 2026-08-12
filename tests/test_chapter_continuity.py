"""章节间连续性改进的测试：结尾交接快照注入、写前转场预检、prev_summary 接线、
前章审校问题回流、ending_excerpt 规则截取。"""

import json
from unittest.mock import AsyncMock, patch

from worldforger.schemas import (
    ConsistencyIssue,
    ConsistencyReport,
    StoryChapter,
)
from worldforger.story.continuity_precheck import build_transition_note
from worldforger.story.story_prompts import (
    build_hard_context,
    build_manuscript_user_payload,
    format_runtime_states,
)
from worldforger.story.story_service import _try_generate_summary_card
from worldforger.story.story_store import (
    beat_path,
    manuscript_path,
    read_summary_card,
    write_summary_card,
    write_text,
)
from worldforger.world_store import create_world, load_world, save_world


def _setup_two_chapter_world(name="连续性测试"):
    w = create_world(name)
    wid = w.meta.id
    w.story.chapters = [
        StoryChapter(id="ch_1", order=1, title="第一章：旧城"),
        StoryChapter(id="ch_2", order=2, title="第二章：森林"),
    ]
    w.characters.entities.append({"id": "prot", "name": "艾伦"})
    save_world(w)
    return wid


def _card_with_location() -> dict:
    return {
        "chapter_id": "ch_1",
        "title": "第一章：旧城",
        "main_events": "艾伦在旧城钟楼击败守卫，夺回了地图。" * 10,  # 超过200字，验证不被截断
        "character_state_changes": [
            {
                "char_id": "prot",
                "name": "艾伦",
                "location_before": "旧城广场",
                "location_after": "旧城钟楼塔顶",
                "emotion_before": "紧张",
                "emotion_after": "疲惫",
                "new_items": "地图残卷",
                "goal_change": "决定前往黑森林",
            }
        ],
        "foreshadowing_planted": [],
        "foreshadowing_resolved": [],
        "ending_hook": "艾伦在塔顶看到远处黑森林升起的烟。",
        "ending_excerpt": "夜风吹过塔顶，艾伦握紧了地图残卷，望向黑森林的方向。",
    }


def _build_payload(wid: str, beat: str = "艾伦走进黑森林，寻找烟的来源。"):
    w = load_world(wid)
    return build_manuscript_user_payload(
        w,
        chapter_id="ch_2",
        macro_outline="",
        beat_text=beat,
        prev_manuscripts=[("ch_1", "……夜风吹过塔顶，艾伦握紧了地图残卷。")],
        user_hint="",
        include_world_md=False,
    )


def test_hard_context_contains_full_ending_snapshot():
    """上一章卡片的位置/钩子/结尾回声完整注入，不被截断为 200+100 字。"""
    wid = _setup_two_chapter_world()
    write_summary_card(wid, "ch_1", _card_with_location())
    w = load_world(wid)

    hard = build_hard_context(w, "ch_2", "艾伦走进黑森林。")

    assert "【前情交接】" in hard
    assert "旧城钟楼塔顶" in hard
    assert "地图残卷" in hard
    assert "艾伦在塔顶看到远处黑森林升起的烟。" in hard  # ending_hook 全文
    assert "夜风吹过塔顶，艾伦握紧了地图残卷" in hard  # ending_excerpt
    # main_events 超过 200 字的部分仍保留（允许放宽到 300）
    assert "艾伦在旧城钟楼击败守卫，夺回了地图。艾伦在旧城钟楼击败守卫，夺回了地图。" in hard


def test_payload_fallback_ending_echo_without_card():
    """无摘要卡片时，上一章原文结尾回声兜底注入。"""
    wid = _setup_two_chapter_world("连续性测试-无卡片")
    payload = _build_payload(wid)
    assert "上一章结尾回声" in payload
    assert "夜风吹过塔顶，艾伦握紧了地图残卷" in payload


def test_precheck_transition_note_on_location_jump():
    """上章在塔顶、本章细纲在黑森林且无过渡 → 注入转场要求。"""
    wid = _setup_two_chapter_world("连续性测试-预检")
    write_summary_card(wid, "ch_1", _card_with_location())

    payload = _build_payload(wid, beat="艾伦走进黑森林，寻找烟的来源。")
    assert "【转场要求】" in payload
    assert "旧城钟楼塔顶" in payload
    assert "瞬移" in payload

    # 细纲提到上章地点（写了转场）→ 不提醒
    payload2 = _build_payload(wid, beat="艾伦从旧城钟楼塔顶下来，连夜赶路，走进黑森林。")
    assert "【转场要求】" not in payload2


def test_precheck_disabled_by_toggle():
    wid = _setup_two_chapter_world("连续性测试-预检开关")
    write_summary_card(wid, "ch_1", _card_with_location())
    w = load_world(wid)
    w.story.writing_defaults.enable_continuity_precheck = False
    save_world(w)

    payload = _build_payload(wid)
    assert "【转场要求】" not in payload


def test_build_transition_note_unit():
    """规则预检函数本身的边界行为。"""
    wid = _setup_two_chapter_world("连续性测试-预检单测")
    write_summary_card(wid, "ch_1", _card_with_location())
    w = load_world(wid)

    # 细纲为空 → 不检查
    assert build_transition_note(w, "ch_2", "") == ""
    # 角色不在本章细纲出场 → 不检查
    assert build_transition_note(w, "ch_2", "路人乙在集市闲逛。") == ""


def test_prev_summary_injected_into_payload():
    """ch.prev_summary 此前只展示不注入，现在必须出现在 payload 中。"""
    wid = _setup_two_chapter_world("连续性测试-前情摘要")
    w = load_world(wid)
    ch2 = next(c for c in w.story.chapters if c.id == "ch_2")
    ch2.prev_summary = "前情摘要：艾伦已夺旧城地图，正前往黑森林。"
    save_world(w)

    payload = _build_payload(wid)
    assert "【前情摘要】" in payload
    assert "艾伦已夺旧城地图，正前往黑森林" in payload


def test_prev_chapter_critical_issues_fed_back():
    """上一章 consistency_report 的 critical 问题回流到本章 payload。"""
    wid = _setup_two_chapter_world("连续性测试-问题回流")
    w = load_world(wid)
    ch1 = next(c for c in w.story.chapters if c.id == "ch_1")
    ch1.consistency_report = ConsistencyReport(
        chapter_id="ch_1",
        total_issues=2,
        verdict="needs_review",
        issues=[
            ConsistencyIssue(
                category="position",
                severity="critical",
                description="艾伦结尾在塔顶，前文却写他在广场休息",
                suggestion="修正为塔顶",
            ),
            ConsistencyIssue(category="pov", severity="info", description="轻微 POV 偏移"),
        ],
    )
    save_world(w)

    payload = _build_payload(wid)
    assert "【前章遗留问题】" in payload
    assert "艾伦结尾在塔顶" in payload
    # info 级别不回流
    assert "轻微 POV 偏移" not in payload


def test_runtime_states_freshness_annotation():
    """runtime_state 注入时标注状态截至章节。"""
    wid = _setup_two_chapter_world("连续性测试-新鲜度")
    w = load_world(wid)
    w.characters.entities[0]["runtime_state"] = {
        "current_location": "旧城钟楼塔顶",
        "current_goal": "前往黑森林",
        "emotional_state": "疲惫",
        "last_updated_chapter": "ch_1",
    }
    save_world(w)
    w = load_world(wid)

    text = format_runtime_states(w, "ch_2")
    assert "截至第1章" in text
    assert "旧城钟楼塔顶" in text


async def test_ending_excerpt_extracted_from_manuscript_tail():
    """ending_excerpt 由程序从正文末尾规则截取，不依赖 LLM 返回。"""
    wid = _setup_two_chapter_world("连续性测试-结尾截取")
    manuscript = "开篇内容。" + "中间段落。" * 100 + "结尾：艾伦独自站在塔顶，久久没有离开。"
    write_text(manuscript_path(wid, "ch_1"), manuscript)

    llm_json = json.dumps({
        "main_events": "艾伦夺回了地图。",
        "character_state_changes": [],
        "foreshadowing_planted": [],
        "foreshadowing_resolved": [],
        "ending_hook": "黑森林升起烟。",
        "ending_excerpt": "这是 LLM 编造的结尾，应被程序覆盖。",
    })
    with patch("worldforger.story.story_service.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = llm_json
        w = load_world(wid)
        err = await _try_generate_summary_card(w, "ch_1", manuscript)

    assert err == ""
    card = read_summary_card(wid, "ch_1")
    assert card is not None
    assert card["ending_excerpt"].endswith("结尾：艾伦独自站在塔顶，久久没有离开。")
    assert "LLM 编造" not in card["ending_excerpt"]
    assert len(card["ending_excerpt"]) <= 400
