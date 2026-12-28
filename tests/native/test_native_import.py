"""``animageo.native`` imports without manim and the classic modules."""
import subprocess
import sys

import pytest

import animageo
from tests.native.conftest import REPO_ROOT

# Built from parts: the root conftest skips any test whose source mentions
# the classic module path or a manim import statement.
CLASSIC = 'animageo.' + 'animageo'
GEO = 'animageo.' + 'geo'
BLOCKED = 'man' + 'im'

_BLOCKER = f"""
import importlib.abc, sys

class _Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name == {BLOCKED!r} or name.startswith({BLOCKED!r} + '.'):
            raise ModuleNotFoundError('blocked: ' + name, name=name)
        return None

sys.meta_path.insert(0, _Block())
"""


def _run(code, *args, extra=()):
    return subprocess.run(
        [sys.executable, *extra, '-c', code, *args],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120,
    )


def test_import_native_with_manim_blocked():
    code = _BLOCKER + f"""
import json
import animageo.native as native
from animageo.native import cli, parity
from animageo.native.kernel import checks, evaluate
with open('animageo/native/parity/v1/scenes/basic_points.json', encoding='utf-8') as fh:
    native.evaluate(json.load(fh)['document'])
with open('animageo/native/parity/v1/text_blocks/text_block_v2_05.json', encoding='utf-8') as fh:
    doc = json.load(fh)['document']
block = native.evaluate(doc).elements['t']['value']['content']
assert native.layout_text_block(block)['lines']
assert 511 in native.text_block_glyph_codes()
assert not native.text_block_glyph_paths([])
assert 'animageo.text_block_render' not in sys.modules
loaded = sorted(m for m in sys.modules
                if m == {BLOCKED!r} or m.startswith({BLOCKED!r} + '.')
                or m == {GEO!r} or m.startswith({GEO!r} + '.') or m == {CLASSIC!r})
print('LOADED', loaded)
"""
    proc = _run(code)
    assert proc.returncode == 0, proc.stderr
    assert 'LOADED []' in proc.stdout


def test_eps_preflight_loads_only_the_lightweight_layout_helpers():
    code = _BLOCKER + f"""
import json
import animageo.native as native
from animageo.native import rendering
assert 'animageo.export_layout' not in sys.modules
with open('animageo/native/parity/v1/ggb/ggb_image.json', encoding='utf-8') as fh:
    doc = json.load(fh)['document']
layout = {{'export': {{'size': {{'width': 2622, 'height': 100}}}}}}
try:
    native.render(doc, fmt='eps', export_layout=layout)
except ValueError as exc:
    assert 'image.by_corners: scene raster limit' in str(exc)
else:
    raise AssertionError('Oversized EPS reached the renderer')
assert 'animageo.export_layout' in sys.modules
assert not any(m in sys.modules for m in ({CLASSIC!r}, {GEO!r}, {BLOCKED!r}))
"""
    proc = _run(code)
    assert proc.returncode == 0, proc.stderr


def test_layout_labels_without_manim():
    code = _BLOCKER + f"""
import json
import animageo.native as native
with open('animageo/native/parity/v1/scenes/a3_chain.json', encoding='utf-8') as fh:
    doc = json.load(fh)['document']
out = native.layout_labels(doc, place=True, export_layout={{'content': {{'source': 'rendered_bounds'}}}})
loaded = sorted(m for m in sys.modules if m == {BLOCKED!r} or m.startswith({BLOCKED!r} + '.') or m == {CLASSIC!r})
print('LABELS', len(out), 'LOADED', loaded)
"""
    proc = _run(code)
    assert proc.returncode == 0, proc.stderr
    assert 'LOADED []' in proc.stdout and 'LABELS 0' not in proc.stdout


def test_style_keys_and_resolve_paint_without_manim():
    code = _BLOCKER + f"""
import json
import animageo.native as native
with open('animageo/native/parity/v1/paint/paint_base.json', encoding='utf-8') as fh:
    case = json.load(fh)['cases'][0]
keys = native.style_keys()
out = native.resolve_paint(case['document'], case['style'])
loaded = sorted(m for m in sys.modules if m == {BLOCKED!r} or m.startswith({BLOCKED!r} + '.') or m == {CLASSIC!r})
print('PAINT', len(keys['types']), len(out['elements']), out == case['expect'], 'LOADED', loaded)
"""
    proc = _run(code)
    assert proc.returncode == 0, proc.stderr
    assert 'LOADED []' in proc.stdout and ' True ' in proc.stdout, proc.stdout



def test_ggb_appearance_does_not_require_manim():
    code = _BLOCKER + f"""
import sys
from animageo.native.convert import build_ggb_style_input, resolve_ggb_appearance
r = build_ggb_style_input(raw={{'elem_type': 'point', 'point_size': 5}}, name='A', classic_style_type='point')
patch = resolve_ggb_appearance(r, {{}}, native_type='point')
assert patch['overrides']['size_px'] == 10
assert {CLASSIC!r} not in sys.modules
print('OK')
"""
    proc = _run(code)
    assert proc.returncode == 0 and 'OK' in proc.stdout, proc.stderr


def test_bridge_loads_geo_only_when_used():
    code = _BLOCKER + f"""
import json
from animageo.native.kernel import bridge
before = sorted(m for m in sys.modules if m.startswith({GEO!r}))
with open('animageo/native/parity/v1/scenes/on_path_chain.json', encoding='utf-8') as fh:
    construction, names = bridge.build_construction(json.load(fh)['document'])
construction.rebuild(full=True)
after = sorted(m for m in sys.modules if m == {BLOCKED!r} or m.startswith({BLOCKED!r} + '.') or m == {CLASSIC!r})
print('BEFORE', before)
print('AFTER', after, construction.element(names.by_id['M']).data is not None)
"""
    proc = _run(code)
    assert proc.returncode == 0, proc.stderr
    assert 'BEFORE []' in proc.stdout
    assert 'AFTER [] True' in proc.stdout


def test_geo_modules_import_on_their_own_without_manim():
    """``import animageo`` no longer loads the geo package when manim is
    missing; ``animageo.geo`` must still import in any module order."""
    for module in ('lib_elements', 'lib_vars', 'lib_commands', 'lib_conic', 'construction'):
        proc = _run(_BLOCKER + f"import {GEO}.{module}\nprint('OK')")
        assert proc.returncode == 0 and 'OK' in proc.stdout, (module, proc.stderr[-2000:])


def _resolved_imports(path):
    """``(module, lazy)`` of every import; ``lazy``: inside a function."""
    import ast
    parts = list(path.relative_to(REPO_ROOT).with_suffix('').parts)
    package = parts[:-1]  # the package of a module, or of an __init__.py itself
    tree = ast.parse(path.read_text(encoding='utf-8'))
    lazy_nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lazy_nodes.update(id(inner) for inner in ast.walk(node))
    for node in ast.walk(tree):
        lazy = id(node) in lazy_nodes
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, lazy
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[:len(package) - node.level + 1]
                yield '.'.join(base + ([node.module] if node.module else [])), lazy
            else:
                yield node.module, lazy


# Modules that reach the classic code on purpose, inside functions only
# (``import animageo.native`` never loads it).
LAZY_ALLOWED = {
    # registry 1.6: a native function is a classic Function with its own style proxy
    'animageo/native/kernel/bridge.py': (GEO, 'numpy', 'animageo.style.proxy'),
    # The public text block atlas is requested lazily, like the renderer itself.
    # 1.9.0a4: video — manim (tempconfig) and render_config inside _render_video;
    # 1.9.0a5: styles and @camera at t — the classic KeyframeSequence inside _apply_extras
    # EPS preflight shares page sizing and fallback resolution with the renderer.
    'animageo/native/rendering.py': (CLASSIC, GEO, 'animageo.labels', 'cairosvg', BLOCKED, 'animageo.render_config',
                                     'animageo.keyframes', 'animageo.text_block_render', 'animageo.export_layout'),
    # backend='tex' loads animageo.ui (manim) on purpose, inside a function
    'animageo/native/labels/layout.py': (GEO, 'animageo.labels', 'animageo.label_placement', 'animageo.style',
                                         'animageo.export_layout', 'animageo.ui', 'numpy'),
    # 1.10.0a1 (L5): the translator reads the classic graph and runs the classic .ggb parser inside its functions
    'animageo/native/convert/__init__.py': (GEO, 'animageo.parsers'),
    # Caption conversion shares the classic TeX and scalar formatting rules.
    'animageo/native/convert/ggb_labels.py': ('animageo.labels', 'animageo.geo.lib_elements'),
    # The independent fixture reference is the classic GGB parser and label resolver.
    'animageo/native/labels/import_fixture.py': ('animageo.geo.construction', 'animageo.labels',
                                                 'animageo.parsers.ggb_parser',
                                                 'animageo.style.config', 'animageo.style.resolver'),
    'animageo/native/convert/construction.py': (GEO,),
    'animageo/native/convert/mapping.py': (GEO,),
    # Appearance transfer calls the shared style and dash rules lazily.
    # Record construction uses the same name normalization as the parser.
    'animageo/native/convert/style.py': ('animageo.style', 'animageo.dash', 'animageo.geo.construction'),
    # The fixture producer (not the facade) also evaluates the classic scene.
    'animageo/native/style_import_fixtures.py': (CLASSIC, 'animageo.geo.construction', 'animageo.parsers',
                                                'animageo.style', 'animageo.dash'),
    # The fill contract uses the classic renderer as its independent reference.
    'animageo/native/fill_import_fixtures.py': (CLASSIC, 'animageo.constants', 'animageo.fill_order',
                                               'animageo.hatch', 'animageo.style'),
    # The mark contract checks actual classic and native renderer paths.
    'animageo/native/marks_import_fixtures.py': (CLASSIC, 'animageo.dash'),
    # 1.11.0rc3: the defaults of style_keys from the built-in style; resolve_paint reads the
    # classic graph through the resolver, as layout_labels
    # 1.13.0: the angle marker fitted to its sides (``rendering.angle_marker_fit``)
    # 1.13.0: kinds of marks — the shared geometry of the decorations (``animageo.mark_shapes``)
    'animageo/native/paint.py': (GEO, 'animageo.style', 'animageo.dash', 'animageo.keyframes',
                                 'animageo.label_placement', 'animageo.labels', 'animageo.hatch',
                                 'animageo.export_layout', 'animageo.angle_marker', 'animageo.mark_shapes', 'animageo.fill_order'),
    'animageo/native/paint_fixtures.py': ('animageo.style',),
    # Spatial paint uses the same style resolver as plane paint.
    # The decoration callback runs only in the renderer or label solver.
    'animageo/native/space/paint.py': ('animageo.style.config', 'animageo.label_placement'),
    'animageo/native/space/marks.py': (GEO, 'numpy'),
    # registry 1.6 (view axes and grid): the colours of the style keys as hex
    'animageo/native/view.py': ('animageo.style.colorspace',),
}


# Leaf modules of pure math outside animageo.native any native module may
# import at module level (1.9.0a4: the easing functions, plan L3 §5.2).
LEAF_ALLOWED = ('animageo.easing',)


def test_native_modules_do_not_import_classic_code():
    """Every import under animageo/native stays in animageo.native (or the
    package root for ``__version__``, or a leaf of :data:`LEAF_ALLOWED`) or
    the standard library."""
    offenders = []
    for path in sorted((REPO_ROOT / 'animageo' / 'native').rglob('*.py')):
        allowed = LAZY_ALLOWED.get(path.relative_to(REPO_ROOT).as_posix(), ())
        for name, lazy in _resolved_imports(path):
            if lazy and any(name == a or name.startswith(a + '.') for a in allowed):
                continue
            if name in LEAF_ALLOWED:
                continue
            top = name.split('.')[0]
            outside_native = top == 'animageo' and name != 'animageo' and not (
                name == 'animageo.native' or name.startswith('animageo.native.'))
            if top == BLOCKED or outside_native or top in ('numpy', 'sympy', 'scipy'):
                offenders.append(f'{path.relative_to(REPO_ROOT)}: {name}')
    assert offenders == []


def test_cli_does_not_import_classic_modules():
    proc = subprocess.run(
        [sys.executable, '-X', 'importtime', '-m', 'animageo.native', 'registry', 'index', '--check'],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    imported = [line.rsplit('|', 1)[-1].strip() for line in proc.stderr.splitlines() if '|' in line]
    assert 'animageo.native' in imported
    assert not [m for m in imported if m.split('.')[0] == BLOCKED or m == CLASSIC or m.startswith(GEO)]


def test_package_import_loads_nothing_heavy():
    # 1.11.0rc1: ``import animageo`` is lazy (PEP 562); the command-line
    # sniffing of 1.10 (``_running_package_main``) is gone with the eager
    # import — ``tests/test_lazy_import.py`` covers the rest
    proc = _run(f"import animageo, sys\nprint('LOADED', sorted(m for m in sys.modules "
                f"if m.split('.')[0] == {BLOCKED!r} or m == {CLASSIC!r}))")
    assert proc.returncode == 0, proc.stderr
    assert 'LOADED []' in proc.stdout
    assert not hasattr(animageo, '_running_package_main')


def test_ggb_appearance_does_not_load_installed_manim():
    code = """
import importlib.util
import sys
assert importlib.util.find_spec('manim') is not None
from animageo.native.convert import compile_ggb_appearance_style, resolve_ggb_appearance

r = {'version': 1, 'name': 'L', 'elem_type': 'line', 'classic_style_type': 'line',
     'obj_color': {'r': 32, 'g': 64, 'b': 96, 'alpha': 0.1},
     'line_thickness': 5, 'line_type': 0, 'line_opacity': 255}
s = compile_ggb_appearance_style({'import': {'colors': {'#204060': 'presets.color.accent'}}})
assert not any(k == 'manim' or k.startswith('manim.') for k in sys.modules)
p = resolve_ggb_appearance(r, s, native_type='line')
assert p['overrides']['stroke'] == 'presets.color.accent'
c = dict(r, elem_type='conic', classic_style_type='conic')
p = resolve_ggb_appearance(c, {'rendering': {'fill_order': 'construction'}}, native_type='conic')
assert 'z_index_fill' not in p['overrides']
assert set(p['sources'].values()) <= {'ggb', 'table', 'policy', 'style', 'per_name'}
assert not any(k == 'manim' or k.startswith('manim.') for k in sys.modules)
"""
    import importlib.util
    if importlib.util.find_spec('manim') is None:
        pytest.skip('requires installed manim to verify it stays unloaded')
    proc = _run(code)
    assert proc.returncode == 0, proc.stderr
