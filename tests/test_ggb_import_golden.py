"""Freeze the original classic import values and exact Cairo SVG byte streams."""
from contextlib import redirect_stdout
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from animageo.native.style_import_cases import LAYOUTS, STYLES, write_style_import_ggb
from animageo.style.resolver import resolve, trace


KEYS = (
    'stroke', 'stroke_width_px', 'tick_width_px', 'stroke_opacity', 'stroke_dash_ratio',
    'stroke_dash_period_px', 'stroke_dash_pattern_px', 'fill', 'fill_opacity', 'fill_pattern',
    'size_px', 'point_shape', 'point_fill', 'font_size_px', 'label_color',
    'label_visible', 'label_mode', 'label_text', 'label_offset_px', 'visible',
    'angle_range', 'arc_size_px', 'tick_count', 'arc_tick_count', 'arrow_head', 'parallel_count',
)
SNAPSHOT = Path(__file__).parent / 'snapshots' / 'ggb_import_classic.json.gz'


def capture(directory, *, svg):
    from manim import tempconfig

    from animageo import AnimaGeoScene
    from animageo.parsers import ggb_parser

    parse = ggb_parser.load

    def without_raw(construction, *args, **kwargs):
        parse(construction, *args, **kwargs)
        for elem in construction.elements:
            elem.ggb_raw = {}

    ggb = directory / 'input.ggb'
    write_style_import_ggb(ggb)
    result = {}
    paths = {}
    with tempconfig({
        'pixel_width': 880, 'pixel_height': 640, 'renderer': 'cairo',
        'media_dir': str(directory / 'media'), 'verbosity': 'ERROR',
        'tex_template': None,
    }):
        for style_name, style in STYLES.items():
            for layout, (content, export) in LAYOUTS.items():
                scene = AnimaGeoScene()
                args = dict(style=style, content=content, export=export)
                with patch.object(ggb_parser, 'load', without_raw if style_name == 'no_raw' else parse):
                    scene.loadGGB(ggb, generate_stubs=False, **args)
                for repeat in range(2):
                    if repeat:
                        scene.applyStyle(**args)
                        scene.updateAllGeometry()
                    key = f'{style_name}/{layout}/{repeat}'
                    result[key] = {
                        e.name: {
                            'layer': e.ggb_style,
                            'resolved': {k: resolve(scene, e, k) for k in KEYS},
                            'sources': {k: trace(scene, e, k)[0] for k in KEYS},
                        }
                        for e in scene.geo.elements if getattr(e, 'ggb_style', None)
                    }
                    # Detach values before the next applyStyle mutates the layer.
                    result[key] = json.loads(json.dumps(result[key]))
                    if svg:
                        out = directory / 'frame.svg'
                        scene.exportSVG(out)
                        paths[key] = out.read_bytes().decode()
    return {'values': result, 'svg': paths}


def test_classic_import_golden():
    import cairo
    import manim

    # Exact Cairo paths/TeX glyphs are platform-specific. Check resolver values
    # everywhere, and the original SVG bytes on the baseline toolchain.
    svg = (sys.platform == 'darwin' and cairo.cairo_version_string() == '1.18.4'
           and manim.__version__ == '0.20.1' and shutil.which('latex')
           and shutil.which('dvisvgm'))
    # Fresh process gives Cairo's monotonic SVG surface IDs the same start.
    output = subprocess.check_output(
        [sys.executable, '-c', 'import runpy, sys; runpy.run_path(sys.argv[1], run_name="__main__")',
         str(Path(__file__).resolve()), '--svg' if svg else '--values']
    )
    actual = json.loads(output)
    with gzip.open(SNAPSHOT, 'rt') as f:
        expected = json.load(f)
    assert actual['values'] == expected['values']
    if svg:
        assert actual['svg'] == expected['svg']


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        with redirect_stdout(sys.stderr):
            captured = capture(Path(tmp), svg='--svg' in sys.argv)
        print(json.dumps(captured, sort_keys=True))
