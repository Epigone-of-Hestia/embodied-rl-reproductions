"""Copy lightweight completed-campaign evidence; retain cloud raw NPZ/assets."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--tag', required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    provenance = []

    def copy(source, relative):
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    for campaign in ['pilot', 'formal', 'trace']:
        source = ROOT / 'runtime/runs' / f'pipeline-{campaign}-{args.tag}'
        meta = json.loads((source / 'suite.json').read_text())
        analysis = json.loads((source / 'analysis.json').read_text())
        if meta['status'] != 'COMPLETED_ANALYSIS_REQUIRED_NO_AUTOMATIC_SHUTDOWN' or analysis['failures']:
            raise RuntimeError('Not an accepted complete campaign: ' + campaign)
        for name in ['suite.json', 'analysis.json', 'config.json']:
            copy(source / name, Path(campaign) / name)
        for run in meta['runs']:
            folder = source / run['name']
            relative = Path(campaign) / run['name']
            report = json.loads((folder / 'pipeline.json').read_text())
            copy(folder / 'pipeline.json', relative / 'pipeline.json')
            for label in report['traces']:
                name = 'trace_' + label + '.json'
                copy(folder / name, relative / name)
            raw = []
            for name in ['initial.npz', 'final.npz', 'console.log']:
                path = folder / name
                raw.append({'path_on_cloud': str(path), 'bytes': path.stat().st_size, 'sha256': digest(path)})
            text = (folder / 'console.log').read_text(errors='replace')
            tail = out / relative / 'console_tail.log'
            tail.write_text('\n'.join(text.splitlines()[-100:]) + '\n', encoding='utf-8')
            if campaign == 'trace':
                images = sorted((folder / 'images').rglob('*.png'))
                if not images:
                    raise RuntimeError('Long trajectory has no image evidence')
                copy(images[-1], relative / 'final_frame.png')
                raw.append({'image_count': len(images), 'representative_image': str(images[-1]), 'sha256': digest(images[-1])})
            provenance.append({'campaign': campaign, 'run': run['name'], 'retained_cloud_files': raw})
    for name in ['trace_0.json', 'trace_1.json', 'analysis_0.json', 'analysis_1.json']:
        copy(ROOT / 'runtime/cupti-probe-003' / name, Path('correlation_probe') / name)
    old = ROOT / 'runtime/runs/pipeline-pilot-new2080ti-001/analysis.json'
    copy(old, Path('failed_kineto_pilot/analysis.json'))
    for name in ['preflight.json', 'pip-freeze.txt', 'conda-explicit.txt']:
        copy(ROOT / 'runtime/deploy_new_instance_20261014' / name, Path('environment') / name)
    for suffix in ['log', 'stage', 'exit']:
        copy(ROOT / 'runtime/profiling_20261015' / f'{args.tag}.{suffix}', Path('controller') / f'campaign.{suffix}')
    (out / 'cloud_retained_provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    inventory = {str(path.relative_to(out).as_posix()): {'bytes': path.stat().st_size, 'sha256': digest(path)}
                 for path in sorted(out.rglob('*')) if path.is_file()}
    (out / 'evidence_manifest.json').write_text(json.dumps({'files': inventory,
        'scope': 'Lightweight forward pipeline evidence. Raw NPZ/models/full consoles remain on cloud; no automatic shutdown.'}, indent=2), encoding='utf-8')
    print('EXPORTED', len(inventory), sum(v['bytes'] for v in inventory.values()), flush=True)


if __name__ == '__main__':
    main()
