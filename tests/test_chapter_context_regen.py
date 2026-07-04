import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from worldforger.schemas import StoryChapter
from worldforger.story.story_store import beat_path, manuscript_path, write_text
from worldforger.story.story_service import regenerate_chapter_context
from worldforger.world_store import create_world, load_world, save_world

client = TestClient(app)


def _summary_json(ch_id: str) -> str:
    return json.dumps(
        {
            "main_events": "主角出发，踏上旅程。",
            "character_state_changes": [],
            "foreshadowing_planted": [],
            "foreshadowing_resolved": [],
            "ending_hook": "危机初现。",
            "chapter_id": ch_id,
        }
    )


def _runtime_json() -> str:
    return json.dumps(
        {
            "prot": {
                "current_location": "旧城门外",
                "current_goal": "寻找真相",
                "emotional_state": "焦虑",
            }
        }
    )


def _setup_world_with_two_chapters():
    w = create_world("上下文再生测试")
    wid = w.meta.id
    w.story.chapters = [
        StoryChapter(id="ch_1", order=1, title="第一章：启程"),
        StoryChapter(id="ch_2", order=2, title="第二章：深入"),
    ]
    w.characters.entities.append({"id": "prot", "name": "主角"})
    save_world(w)
    write_text(manuscript_path(wid, "ch_1"), "主角离开旧城，向未知出发。")
    write_text(beat_path(wid, "ch_2"), "主角进入森林，遇到神秘人物。")
    return wid, w


@pytest.mark.anyio
@patch("worldforger.chapter_indexer.ChapterIndexer")
@patch("worldforger.story.story_service.chat_completion", new_callable=AsyncMock)
async def test_regenerate_chapter_context_service(mock_chat, mock_indexer):
    wid, w = _setup_world_with_two_chapters()
    mock_chat.side_effect = [_summary_json("ch_1"), _runtime_json(), "前情摘要：主角已离开旧城，即将进入森林。"]

    inst = MagicMock()
    inst.retrieve_for_chapter.return_value = [
        {
            "text": "旧城场景描述",
            "metadata": {
                "source_type": "manuscript",
                "chapter_order": 1,
                "chapter_title": "第一章：启程",
                "unit_type": "场景",
            },
        }
    ]
    mock_indexer.return_value = inst

    result = await regenerate_chapter_context(w, "ch_1")

    assert result["chapter_id"] == "ch_1"
    assert result["next_chapter_id"] == "ch_2"
    assert "主角已离开旧城" in result["prev_summary"]
    assert len(result["rag_chunks"]) == 1
    assert result["rag_chunks"][0]["metadata"]["chapter_title"] == "第一章：启程"

    ch1 = next(c for c in w.story.chapters if c.id == "ch_1")
    assert ch1.summary_card is not None
    assert "主角出发" in ch1.summary_card.main_events

    ch2 = next(c for c in w.story.chapters if c.id == "ch_2")
    assert "主角已离开旧城" in ch2.prev_summary

    prot = next(e for e in w.characters.entities if e["id"] == "prot")
    assert prot["runtime_state"]["current_location"] == "旧城门外"

    inst.remove_chapter.assert_called_once_with("ch_1")
    inst.index_chapter.assert_called_once()


@pytest.mark.anyio
@patch("worldforger.chapter_indexer.ChapterIndexer")
@patch("worldforger.story.story_service.chat_completion", new_callable=AsyncMock)
async def test_regenerate_chapter_context_service_runtime_empty_reply(mock_chat, mock_indexer):
    wid, w = _setup_world_with_two_chapters()
    mock_chat.side_effect = [
        _summary_json("ch_1"),
        "",  # runtime_states 返回空
        "前情摘要：主角已离开旧城。",
    ]
    inst = MagicMock()
    inst.retrieve_for_chapter.return_value = []
    mock_indexer.return_value = inst

    result = await regenerate_chapter_context(w, "ch_1")

    assert result["chapter_id"] == "ch_1"
    assert "runtime_states" in result["errors"]
    assert "LLM 返回为空" in result["errors"]["runtime_states"]
    # 角色运行时状态未被覆盖
    prot = next(e for e in w.characters.entities if e["id"] == "prot")
    assert "runtime_state" not in prot


@pytest.mark.anyio
@patch("worldforger.chapter_indexer.ChapterIndexer")
@patch("worldforger.story.story_service.chat_completion", new_callable=AsyncMock)
async def test_regenerate_chapter_context_service_no_next_chapter(mock_chat, mock_indexer):
    w = create_world("上下文再生测试-无下一章")
    wid = w.meta.id
    w.story.chapters = [StoryChapter(id="ch_1", order=1, title="第一章")]
    save_world(w)
    write_text(manuscript_path(wid, "ch_1"), "主角出发。")
    mock_chat.side_effect = [_summary_json("ch_1"), _runtime_json()]
    inst = MagicMock()
    mock_indexer.return_value = inst

    result = await regenerate_chapter_context(w, "ch_1")

    assert result["chapter_id"] == "ch_1"
    assert result["next_chapter_id"] is None
    assert result["prev_summary"] == ""
    assert "没有下一章" in result["errors"]["next_chapter"]


@patch("app.main.regenerate_chapter_context")
def test_api_regenerate_context_success(mock_regen):
    wid, w = _setup_world_with_two_chapters()
    mock_regen.return_value = {
        "chapter_id": "ch_1",
        "next_chapter_id": "ch_2",
        "prev_summary": "前情摘要。",
        "rag_chunks": [{"text": "旧城", "metadata": {"source_type": "manuscript"}}],
        "errors": {},
    }

    r = client.post(f"/api/worlds/{wid}/story/chapters/ch_1/regenerate-context")
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["prev_summary"] == "前情摘要。"
    assert data["rag_chunks"][0]["text"] == "旧城"


def test_api_regenerate_context_no_manuscript():
    w = create_world("上下文再生-无文稿")
    wid = w.meta.id
    w.story.chapters = [StoryChapter(id="ch_1", order=1, title="第一章")]
    save_world(w)
    r = client.post(f"/api/worlds/{wid}/story/chapters/ch_1/regenerate-context")
    assert r.status_code == 400
    assert "暂无正文" in r.json()["detail"]


def test_api_regenerate_context_chapter_not_found():
    w = create_world("上下文再生-章节不存在")
    wid = w.meta.id
    save_world(w)
    r = client.post(f"/api/worlds/{wid}/story/chapters/not_exist/regenerate-context")
    assert r.status_code == 404
