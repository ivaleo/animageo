"""Regenerate the additional fixed font metrics for text-block/v2.

Run with the repository on PYTHONPATH and the same tools as build_label_metrics.
On a fresh TeX Live system mktextfm may need to generate the T2A bold italic
metric before the first run. Only fixed font names reach the probe.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from build_label_metrics import REPO_ROOT, _rounded, glyph_inks, kpsewhich, parse_tfm

from animageo.native.labels.block_fonts import EXTRA_FONTS


def build():
    if not subprocess.run(['kpsewhich', 'labi1000.tfm'], capture_output=True, check=False).stdout.strip():
        subprocess.run(['mktextfm', 'labi1000'], check=True, capture_output=True, timeout=60)
    tfms = {name: parse_tfm(kpsewhich(name + '.tfm')) for name in EXTRA_FONTS}
    with tempfile.TemporaryDirectory(prefix='animageo_block_metrics_') as tmp:
        inks = glyph_inks(EXTRA_FONTS, tfms, Path(tmp))
    fonts = {}
    for name, tfm in tfms.items():
        fonts[name] = {
            'params': tfm['params'],
            'chars': {str(c): info + inks[name].get(c, []) for c, info in tfm['chars'].items()},
        }
    return _rounded({'format': 'animageo-block-metrics/v1', 'fonts': fonts})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--out', type=Path, default=REPO_ROOT / 'animageo/native/labels/block_metrics.json')
    args = parser.parse_args()
    text = json.dumps(build(), sort_keys=True, separators=(',', ':')) + '\n'
    if args.check:
        if text != args.out.read_text(encoding='utf-8'):
            raise SystemExit(f'{args.out} differs')
        print('up to date')
    else:
        args.out.write_text(text, encoding='utf-8')
        print(f'wrote {args.out} ({len(text)} bytes)')
