"""标点规范化规则引擎的单元测试（确定性规则，无 LLM）。

注意：输入统一使用中文弯引号 “”，因为规范化流程会先把半角引号转换为弯引号。
"""

from worldforger.punctuation_normalize import normalize_punctuation


def test_dialogue_tag_comma_inside_quote():
    """引号内缺句末标点时，逗号补在引号内（GB/T 规范）。"""
    text = '“我们走吧”他说。'
    out, changes = normalize_punctuation(text)
    assert '“我们走吧，”他说。' in out
    assert '“我们走吧”，他说' not in out


def test_dialogue_tag_keeps_existing_punctuation():
    """引号内已有句末标点时不加逗号。"""
    for text in ['“我们走吧。”他说。', '“快走！”她喊。', '“为什么？”他问。']:
        out, _ = normalize_punctuation(text)
        assert out == text


def test_halfwidth_period_to_fullwidth():
    """中文语境的英文句点转中文句号。"""
    out, _ = normalize_punctuation("他停下了脚步.四周一片寂静.")
    assert "他停下了脚步。四周一片寂静。" in out


def test_period_preserved_between_digits():
    """小数点与章节编号中的点号保留。"""
    out, _ = normalize_punctuation("价格是 3.14 元，见 ch.3 节")
    assert "3.14" in out
    assert "ch.3" in out


def test_ellipsis_and_comma_fullwidth():
    out, _ = normalize_punctuation("他沉默了...然后说:走吧,别回头")
    assert "……" in out
    assert "：" in out
    assert "，" in out


def test_dialogue_tag_mixed_text():
    """混合文本：只修缺标点的，不动已正确的。"""
    text = '“走”他说。“不走。”她答道。“真的吗”他问。'
    out, _ = normalize_punctuation(text)
    assert '“走，”他说。' in out
    assert '“不走。”她答道。' in out
    assert '“真的吗，”他问。' in out


def test_ascii_quotes_converted_before_dialogue_fix():
    """半角引号先转弯引号，再做对话标点修复。"""
    out, _ = normalize_punctuation('"我们走吧"他说。')
    assert '“我们走吧，”他说。' in out
