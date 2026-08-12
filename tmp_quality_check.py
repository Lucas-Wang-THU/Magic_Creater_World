# -*- coding: utf-8 -*-
"""真实 LLM 端到端质量验证：生成两章并输出统计信息。

运行：E:\\ananconda\\envs\\Agent\\python.exe -X utf8 tmp_quality_check.py
"""
import asyncio
import sys
import time

from worldforger.schemas import StoryChapter
from worldforger.story.story_service import generate_chapter_beats, generate_manuscript
from worldforger.story.story_store import (
    macro_outline_path,
    manuscript_path,
    read_text,
    write_text,
)
from worldforger.world_store import create_world, load_world, save_world

WORLD_NAME = "质量验证-临溪镇"

MACRO = """# 故事粗纲

世界观：边陲小镇临溪镇，镇外有通往矿山的古道。近来矿山深处传出异响，夜里常有灯火在林间游移。

## 第一章：归来
林晚舟回到阔别三年的临溪镇，发现镇口的老槐树被雷劈焦了一半。她在茶棚遇到旧识周横——如今是镇上的猎户。周横欲言又止，只警告她夜里别走古道。本章结尾：林晚舟在镇东废弃的驿站落脚，深夜听见屋顶有指甲刮擦瓦片的声音。

## 第二章：夜探
林晚舟循着声音登上驿站屋顶，发现一只受伤的白狐和一卷浸血的布防图。她决定带着图去矿山找周横对质。本章结尾：她在古道半途被两个蒙面人拦下。
"""


def setup_world():
    w = create_world(WORLD_NAME)
    w.meta.genre_tags = ["武侠", "悬疑"]
    w.story.summary = "边陲小镇的矿山异响与一份布防图引发的追查。"
    w.story.chapters = [
        StoryChapter(id="ch_1", order=1, title="第一章：归来"),
        StoryChapter(id="ch_2", order=2, title="第二章：夜探"),
    ]
    w.characters.entities = [
        {"id": "lin", "name": "林晚舟", "cast_role": "主角",
         "personality": "冷静、观察力敏锐，嘴上不饶人", "background": "三年前离开临溪镇，如今为查一桩旧事归来"},
        {"id": "zhou", "name": "周横", "cast_role": "配角",
         "personality": "粗犷寡言，重情义", "background": "镇上的猎户，林晚舟的旧识"},
    ]
    save_world(w)
    write_text(macro_outline_path(w.meta.id), MACRO)
    return w.meta.id


async def run():
    wid = setup_world()
    print(f"[setup] world_id={wid}", flush=True)

    for cid in ["ch_1", "ch_2"]:
        w = load_world(wid)
        t0 = time.time()
        beats = await generate_chapter_beats(
            w, chapter_ids=[cid], prompt="按粗纲写本章细纲，3-5 个场景。",
            creative_mode=None, include_world_md=False,
        )
        print(f"[beats] {cid} done in {time.time()-t0:.0f}s, keys={list(beats.keys())}", flush=True)

        w = load_world(wid)
        t0 = time.time()
        text = await generate_manuscript(
            w, chapter_id=cid, prompt="", creative_mode=None, person=None,
            attach_prev_chapters=3, include_world_md=False,
        )
        dt = time.time() - t0
        n = len(text)
        print(f"[manuscript] {cid} done in {dt:.0f}s, {n} chars", flush=True)

    # 汇总
    w = load_world(wid)
    for c in w.story.chapters:
        p = manuscript_path(wid, c.id)
        body = read_text(p)
        hook = c.summary_card.ending_hook if c.summary_card else "(无卡片)"
        loc_changes = ""
        if c.summary_card and c.summary_card.character_state_changes:
            loc_changes = "; ".join(
                f"{ch.get('name')}→{ch.get('location_after')}"
                for ch in c.summary_card.character_state_changes
            )
        print(f"[result] {c.id} {c.title}: {len(body)} chars on disk, word_count={c.word_count}", flush=True)
        print(f"  hook: {hook}", flush=True)
        print(f"  locations: {loc_changes}", flush=True)
        print(f"  file: {p}", flush=True)
    ch2 = next(c for c in w.story.chapters if c.id == "ch_2")
    print(f"[prev_summary] {ch2.prev_summary[:200]}", flush=True)
    if ch2.consistency_report:
        print(f"[ch2 consistency] verdict={ch2.consistency_report.verdict}, issues={ch2.consistency_report.total_issues}", flush=True)
    print("[done]", flush=True)


if __name__ == "__main__":
    asyncio.run(run())
