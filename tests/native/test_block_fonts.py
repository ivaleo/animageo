"""A closed atlas shared by the editor, vector renderer and TeX exporter."""
import pytest


def test_fonts_are_complete_and_stable():
    from animageo.native.labels.block_fonts import FONTS, font_metrics, glyph, glyph_slot
    from animageo.native.text_block import _glyph
    for face in ('labx1000', 'lati1000', 'labi1000'):
        assert set(font_metrics(face)['chars']) == set(range(256))
    assert set(font_metrics('cmex10')['chars']) == set(range(128))
    codes = set()
    for face in FONTS:
        for slot, metrics in font_metrics(face)['chars'].items():
            item = glyph(face, slot)
            assert item['code'] not in codes
            codes.add(item['code'])
            assert glyph_slot(item['code']) == (face, slot)
            assert bool(item['ink']) == (len(metrics) == 8)
    assert glyph('larm1000', 197) == dict(_glyph(197, 0, 0), scaleX=1, scaleY=1)
    for code in (-1, 277, 500, 10_000_000, True, '65', 65.5):
        with pytest.raises(ValueError, match='glyph'):
            glyph_slot(code)


def test_rule_and_transformed_glyphs():
    from animageo.native.labels.block_fonts import glyph, rule, shifted, scaled
    original = glyph('labi1000', 198)
    twice = scaled(original, 2)
    positioned = shifted(twice, 5, -1)
    assert positioned == glyph('labi1000', 198, 5, -1, 2)
    assert original['scaleX'] == 1 and original['x'] == twice['x'] == 0
    assert positioned['ink'] == pytest.approx([2 * n + (5 if i % 2 == 0 else -1)
                                                for i, n in enumerate(original['ink'])])
    rect = rule(0.5, -1, 1.5, 0.1)
    assert rect['ink'] == pytest.approx([0.5, -1, 2, -0.9])
    assert (rect['scaleX'], rect['scaleY']) == (1.5, 0.1)
