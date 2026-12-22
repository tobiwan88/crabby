"""Keep build output out of git and markdown links intact.

Images are tracked only when a README.md embeds them. Archives, reports and
quotation packages are rebuilt from source and never committed.
"""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
IMAGES = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp'}
OUTPUT = {'.zip', '.gz', '.pdf', '.rpt', '.mp4', '.webm'}
LINK = re.compile(r'\]\(([^)\s]+)\)|(?:src|href|srcset)="([^"]+)"')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).split('\0')[:-1]


def links(doc):
    for match in LINK.finditer((ROOT / doc).read_text()):
        target = (match[1] or match[2]).split('#')[0]
        if target and '://' not in target and not target.startswith('mailto:'):
            yield target, (ROOT / doc).parent.joinpath(target).resolve()


def main():
    tracked = [p for p in git('ls-files', '-z') if (ROOT / p).exists()]
    docs = [p for p in tracked if p.endswith('.md') and not p.startswith('.agents/')]
    embedded = {path for doc in docs if Path(doc).name == 'README.md'
                for _, path in links(doc) if path.suffix.lower() in IMAGES}
    errors = []
    for name in tracked:
        suffix = Path(name).suffix.lower()
        if suffix in OUTPUT or name.startswith('manufacturing/JLCPCB-') and not name.endswith('.md'):
            errors.append(f'build output is tracked: {name}')
        elif suffix in IMAGES and ROOT / name not in embedded:
            errors.append(f'image is not embedded by a README.md: {name}')
    # A link may point at a tracked or new file, never at ignored build output.
    present = tracked + git('ls-files', '-z', '--others', '--exclude-standard')
    known = {ROOT / p for p in present}
    known |= {parent for path in known for parent in path.parents}
    for doc in docs:
        errors += [f'{doc}: link to missing or ignored file {target}'
                   for target, path in links(doc) if path not in known]
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'{len(tracked)} tracked files, {len(docs)} documents, no build output or broken links')


if __name__ == '__main__':
    main()
