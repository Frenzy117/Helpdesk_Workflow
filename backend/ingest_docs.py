import json
import os
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

from chunk_docs import chunk_file

load_dotenv()

DATASET = 'beatafaron/hr-corporate-data-bilingual-enpl-bronze-layer'
SUBPATH = Path('company_bronze') / 'data' / 'content' / 'policies'
OUT_PATH = Path(os.environ['CHUNKS_PATH'])
if not OUT_PATH.is_absolute():
    OUT_PATH = Path(__file__).resolve().parent / OUT_PATH


def get_policies_dir():
    override = os.getenv('POLICIES_DIR')       # point this at a local copy to work offline
    if override:
        return Path(override)
    import kagglehub                            # imported here so the rest of the file works offline

    root = Path(kagglehub.dataset_download(DATASET))
    policies = root / SUBPATH
    if not policies.is_dir():
        names = sorted(p.name for p in root.iterdir())
        raise SystemExit(f'Folder not found: {policies}. Top level of the dataset: {names}')
    return policies


def main():
    policies = get_policies_dir()
    files = sorted(p for p in policies.rglob('*') if p.is_file())
    print('Policies folder:', policies)
    print(len(files), 'files | by extension:', dict(Counter(p.suffix.lower() for p in files)))
    english = [p for p in files if p.suffix.lower() == '.docx' and p.stem.endswith('_en')]
    print(len(english), 'English .docx files selected')

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with OUT_PATH.open('w', encoding='utf-8') as out:
        for f in english:
            try:
                chunks = chunk_file(f)
            except Exception as exc:             # bronze data is messy, so report and continue
                print('SKIPPED', f.name, '->', exc)
                continue
            total += len(chunks)
            for c in chunks:
                out.write(json.dumps(c, ensure_ascii=False) + chr(10))
    print('Wrote', total, 'chunks to', OUT_PATH)


if __name__ == '__main__':
    main()