# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: Apache-2.0

"""Stage a self-contained web build without writing to the web checkout."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--web', type=Path, default=ROOT.parent / 'sustech-campus-walk')
    parser.add_argument('--model', type=Path, default=ROOT / 'model/SUSTech-Campus.blend',
                        help='Blender scene to export (default: model/SUSTech-Campus.blend)')
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--out', type=Path, help='New staging folder outside both repositories')
    parser.add_argument('--check-only', action='store_true', help='Check existing web assets without Blender')
    args = parser.parse_args()
    source = args.web.resolve() / 'public'
    model = args.model.resolve()
    if not (source / 'js' / 'geometry.js').is_file():
        parser.error('Pass the path to the web checkout with --web')
    if not args.check_only and not model.is_file():
        parser.error(f'Blender scene not found at {model}. Pass a valid path with --model.')
    if '/' in args.blender:
        args.blender = str(Path(args.blender).resolve())
    if args.out:
        out = args.out.resolve()
        if out.is_relative_to(source.parent) or out.is_relative_to(ROOT) or out.exists():
            parser.error('--out must be a new folder outside both repositories')
        out.mkdir(parents=True)
    else:
        out = Path(tempfile.mkdtemp(prefix='campus-studio-'))
    print('Staging folder', out, flush=True)
    site = out / 'public'
    assets = site / 'assets'
    shutil.copytree(source, site)
    shutil.copytree(ROOT / 'tools', out / 'tools', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copyfile(ROOT / 'package.json', out / 'package.json')

    def run(*argv):
        subprocess.run(argv, cwd=out, check=True)

    def check_ground():
        for walk, flag in [('walk42.json', '--frontages'), ('walk41.json', '--campus')]:
            run('node', 'tools/check_paving40.js', ROOT / 'audit' / walk, site, flag)
        run(sys.executable, 'tools/check_plaza_lawn.py', site)

    if args.check_only:
        check_ground()
        return

    def blender(script, *argv):
        run(args.blender, '-b', model, '--python-exit-code', '1', '-P', out / 'tools' / f'{script}.py',
            *(['--', *argv] if argv else []))

    # Only replace generated directories in this newly created staging tree.
    for folder in ('regions', 'lawn', 'tiles', 'trees'):
        shutil.rmtree(assets / folder)
    scratch = out / 'geometry'
    scratch.mkdir()
    blender('street_fixtures')
    blender('export_map', scratch / 'preview.glb', '--preview')
    blender('export_map', scratch / 'map.glb')
    blender('export_surround', scratch / 'surround.glb')
    for atlas in ('cladding.webp', 'luminance.webp'):
        shutil.copyfile(scratch / atlas, assets / atlas)
    blender('export_tiles', assets / 'tiles')
    trees = assets / 'trees'
    blender('export_trees', '--output', trees)
    blender('export_tree_variants', trees)
    blender('export_understory', trees)
    blender('export_lamps', assets / 'lamps.bin')
    blender('export_people', assets)
    blender('export_vehicles', assets / 'vehicles.bin')
    blender('export_banyan', assets)
    blender('export_relief', assets)
    blender('export_surface_hd', assets)
    run('node', 'tools/pack.js', scratch, assets, 'preview', 'map', 'surround')
    run('node', 'tools/regions.js')
    run('node', 'tools/surface.js')
    run('node', 'tools/export_reflections.js')
    run('node', 'tools/export_lawn.js')
    check_ground()
    # The consolidated map is used by offline builders only.
    (assets / 'map.geo').replace(scratch / 'map.geo')
    print('Validated site', site)


if __name__ == '__main__':
    main()
