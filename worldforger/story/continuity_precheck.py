"""章节写前连续性预检（规则版，不走 LLM）。

对比上一章摘要卡片中各角色的结尾位置（location_after）与本章细纲文本，
若角色上章结尾所在地点在本章细纲中完全找不到对应（地名未出现、也非世界
地理中已知区域的别名/包含关系），则生成"转场要求"提示，注入写作 prompt，
防止角色在新一章无理由瞬移——这是前后章"对不上"最常见的来源。
"""

from __future__ import annotations

from worldforger.schemas import World


def _location_matches_beat(location: str, beat_text: str, region_names: list[str]) -> bool:
    """判断地点是否与细纲文本相容：直接出现，或与其所属/包含的地理区域名互含。"""
    loc = location.strip()
    if not loc:
        return True
    if loc in beat_text:
        return True
    # 细纲中出现的地名可能是上级区域（如 loc="旧城区酒馆"，beat 写"旧城区"）
    for name in region_names:
        if not name:
            continue
        if name in loc and name in beat_text:
            return True
        if loc in name and name in beat_text:
            return True
    return False


def _region_names(world: World) -> list[str]:
    geo = getattr(world, "geography", None)
    regions = getattr(geo, "regions", None) or []
    names: list[str] = []
    for r in regions:
        if isinstance(r, dict) and r.get("name"):
            names.append(str(r["name"]))
    return names


def build_transition_note(world: World, chapter_id: str, beat_text: str) -> str:
    """生成写前转场提醒文本；无位置跳跃时返回空串。

    仅在上一章存在摘要卡片且本章细纲非空时生效。
    """
    if not beat_text.strip():
        return ""
    from worldforger.story.story_store import summaries_before

    cards = summaries_before(world.meta.id, chapter_id, 1, world)
    if not cards:
        return ""
    changes = cards[0].get("character_state_changes") or []
    if not isinstance(changes, list) or not changes:
        return ""

    region_names = _region_names(world)
    mismatches: list[str] = []
    for chg in changes:
        if not isinstance(chg, dict):
            continue
        loc = (chg.get("location_after") or "").strip()
        if len(loc) < 2:
            continue
        name = chg.get("name") or chg.get("char_id", "?")
        # 角色若不在本章细纲中出场，则无需转场
        if name != "?" and name not in beat_text and (chg.get("char_id") or "") not in beat_text:
            continue
        if not _location_matches_beat(loc, beat_text, region_names):
            mismatches.append(f"- {name}：上章结尾位于「{loc}」，而本章细纲场景未提及此地")

    if not mismatches:
        return ""
    lines = [
        "【转场要求】以下角色的位置在本章与上章结尾之间存在跳跃：",
        *mismatches,
        "写作时必须在本章开篇或首次出场处交代转场过程（赶路、时间推移、被带走等），"
        "严禁让角色无理由瞬移到新地点；若本章为倒叙/插叙，请明确标注时间线。",
    ]
    return "\n".join(lines)
