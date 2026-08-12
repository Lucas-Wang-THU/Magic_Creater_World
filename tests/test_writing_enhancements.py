"""写作增强测试：默认目标字数、RAG top-k 配置、RAG 查询 API、文风 addon 开关。"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from worldforger.schemas import StoryChapter
from worldforger.story.story_prompts import (
    build_manuscript_user_payload,
    manuscript_system,
    resolve_target_word_count,
)
from worldforger.story.story_service import _try_retrieve_rag_chunks
from worldforger.story.story_store import beat_path, write_text
from worldforger.world_store import create_world, load_world, save_world

client = TestClient(app)


def _make_world(name="写作增强测试"):
    w = create_world(name)
    w.story.chapters = [
        StoryChapter(id="ch_1", order=1, title="第一章"),
        StoryChapter(id="ch_2", order=2, title="第二章"),
    ]
    save_world(w)
    return w.meta.id


def _payload(wid: str) -> str:
    w = load_world(wid)
    return build_manuscript_user_payload(
        w,
        chapter_id="ch_2",
        macro_outline="",
        beat_text="主角继续旅程。",
        prev_manuscripts=[],
        user_hint="",
        include_world_md=False,
    )


# ── 默认目标字数 ──

def test_default_target_word_count_4000_in_payload():
    """章节未设目标字数时，用全局默认 4000 注入字数要求。"""
    wid = _make_world()
    payload = _payload(wid)
    assert "本章目标 4,000 字" in payload


def test_chapter_explicit_target_overrides_default():
    wid = _make_world("写作增强测试-章节覆盖")
    w = load_world(wid)
    ch2 = next(c for c in w.story.chapters if c.id == "ch_2")
    ch2.target_word_count = 3000
    save_world(w)
    payload = _payload(wid)
    assert "本章目标 3,000 字" in payload
    assert "4,000" not in payload


def test_default_target_zero_means_no_wordcount_block():
    wid = _make_world("写作增强测试-不限制")
    w = load_world(wid)
    w.story.writing_defaults.default_target_word_count = 0
    save_world(w)
    payload = _payload(wid)
    assert "本章目标" not in payload


def test_resolve_target_word_count_priority():
    wid = _make_world("写作增强测试-helper")
    w = load_world(wid)
    ch2 = next(c for c in w.story.chapters if c.id == "ch_2")
    assert resolve_target_word_count(w, ch2) == 4000
    ch2.target_word_count = 2500
    assert resolve_target_word_count(w, ch2) == 2500
    assert resolve_target_word_count(w, None) == 4000


# ── 文风 addon ──

def test_tension_charm_addon_on_by_default():
    wid = _make_world("写作增强测试-文风")
    w = load_world(wid)
    sys_prompt = manuscript_system(w, creative_mode=None, person=None)
    assert "叙事张力" in sys_prompt
    assert "人物魅力" in sys_prompt
    assert "潜台词" in sys_prompt
    # 网文风默认开启
    assert "网文爽点" in sys_prompt


def test_tension_charm_addon_disabled():
    wid = _make_world("写作增强测试-文风关")
    w = load_world(wid)
    w.story.writing_defaults.enable_tension_style = False
    w.story.writing_defaults.enable_webnovel_style = False
    save_world(w)
    w = load_world(wid)
    sys_prompt = manuscript_system(w, creative_mode=None, person=None)
    assert "叙事张力" not in sys_prompt
    assert "网文爽点" not in sys_prompt


# ── RAG top_k 配置 ──

async def test_retrieve_chunks_uses_configured_top_k():
    wid = _make_world("写作增强测试-topk")
    w = load_world(wid)
    w.story.writing_defaults.rag_top_k = 8
    save_world(w)
    w = load_world(wid)
    write_text(beat_path(wid, "ch_2"), "主角进入黑森林。")

    inst = MagicMock()
    inst.retrieve_for_chapter.return_value = []
    with patch("worldforger.chapter_indexer.ChapterIndexer", return_value=inst):
        await _try_retrieve_rag_chunks(w, "ch_2", "主角进入黑森林。")

    assert inst.retrieve_for_chapter.call_args.kwargs["top_k"] == 8


# ── RAG 查询 API ──

def _mock_indexer_chunks():
    return [
        {
            "chunk_id": "a1",
            "document": "主角在旧城钟楼夺回了地图残卷。",
            "distance": 0.21,
            "metadata": {
                "source_type": "manuscript",
                "chapter_id": "ch_1",
                "chapter_title": "第一章",
                "chapter_order": 1,
                "scene_index": 2,
            },
        },
        {
            "chunk_id": "b2",
            "document": "黑森林终年弥漫着灰雾。",
            "distance": 0.35,
            "metadata": {
                "source_type": "world_md",
                "chapter_id": "",
                "chapter_title": "",
            },
        },
    ]


def test_rag_query_api_free_query():
    wid = _make_world("写作增强测试-rag-api")
    inst = MagicMock()
    inst.retrieve.return_value = _mock_indexer_chunks()
    with patch("worldforger.chapter_indexer.ChapterIndexer", return_value=inst):
        r = client.post(f"/api/worlds/{wid}/story/rag/query", json={"query": "黑森林", "top_k": 3})
    assert r.status_code == 200
    data = r.json()
    assert data["top_k"] == 3
    assert data["result_count"] == 2
    groups = {g["chapter_id"]: g for g in data["groups"]}
    assert "ch_1" in groups
    assert groups["ch_1"]["chapter_title"] == "第一章"
    assert groups["ch_1"]["chunks"][0]["text"].startswith("主角在旧城钟楼")
    assert groups["ch_1"]["best_distance"] == 0.21
    # 非章节内容聚合到占位组
    assert "(非章节内容)" in groups
    inst.retrieve.assert_called_once_with("黑森林", top_k=3)


def test_rag_query_api_chapter_mode():
    wid = _make_world("写作增强测试-rag-chapter")
    write_text(beat_path(wid, "ch_2"), "主角进入黑森林寻找烟的来源。")
    inst = MagicMock()
    inst.retrieve_for_chapter.return_value = _mock_indexer_chunks()[:1]
    with patch("worldforger.chapter_indexer.ChapterIndexer", return_value=inst):
        r = client.post(f"/api/worlds/{wid}/story/rag/query", json={"chapter_id": "ch_2"})
    assert r.status_code == 200
    data = r.json()
    assert data["result_count"] == 1
    # top_k 缺省用 rag_top_k（默认 5）
    assert inst.retrieve_for_chapter.call_args.kwargs["top_k"] == 5


def test_rag_query_api_requires_query_or_chapter():
    wid = _make_world("写作增强测试-rag-400")
    r = client.post(f"/api/worlds/{wid}/story/rag/query", json={})
    assert r.status_code == 400


def test_rag_query_api_chapter_not_found():
    wid = _make_world("写作增强测试-rag-404")
    with patch("worldforger.chapter_indexer.ChapterIndexer", return_value=MagicMock()):
        r = client.post(f"/api/worlds/{wid}/story/rag/query", json={"chapter_id": "nope"})
    assert r.status_code == 404
