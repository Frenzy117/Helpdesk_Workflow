import json
import os
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

REQUIRED = ['chunk_id', 'doc_id', 'language', 'version', 'section', 'section_type', 'has_placeholder', 'text']


def main(path):
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        raise SystemExit('FAIL: ' + str(path) + ' is missing or empty')

    rows, bad_lines = [], 0
    for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            bad_lines += 1
            print('FAIL: line', n, 'is not valid JSON')
    print('Chunks loaded:', len(rows), '| invalid lines:', bad_lines)

    missing = [r.get('chunk_id', '?') for r in rows if any(k not in r for k in REQUIRED)]
    print('PASS' if not missing else 'FAIL', '- every chunk has all required fields', missing[:5])

    ids = Counter(r['chunk_id'] for r in rows)
    dup_ids = [i for i, c in ids.items() if c > 1]
    print('PASS' if not dup_ids else 'FAIL', '- chunk_id values are unique', dup_ids[:5])

    short = [r['chunk_id'] for r in rows if len(r['text']) < 60]
    print('PASS' if not short else 'WARN', '- no near-empty chunks (under 60 characters)', short[:5])

    sizes = [len(r['text']) for r in rows]
    print('Size in characters: min', min(sizes), '| median', int(statistics.median(sizes)), '| max', max(sizes))
    huge = [r['chunk_id'] for r in rows if len(r['text']) > 1500]
    print('PASS' if not huge else 'WARN', '- no oversized chunks (over 1500 characters)', huge[:5])

    texts = Counter(r['text'] for r in rows)
    exact_dupes = sum(c - 1 for c in texts.values() if c > 1)
    print('PASS' if exact_dupes == 0 else 'WARN', '- exact duplicate chunk texts:', exact_dupes)

    no_version = sorted({r['doc_id'] for r in rows if not r['version']})
    print('PASS' if not no_version else 'WARN', '- every document has a version', no_version[:5])

    per_doc = Counter(r['doc_id'] for r in rows)
    print('Documents represented:', len(per_doc))
    for doc, count in sorted(per_doc.items()):
        print('  ', doc, '->', count, 'chunks')
    print('Languages:', dict(Counter(r['language'] for r in rows)))
    print('Section types:', dict(Counter(r['section_type'] for r in rows)))
    print('Chunks with unfilled placeholders:', sum(1 for r in rows if r['has_placeholder']))

    print('--- three random samples')
    for r in random.sample(rows, min(3, len(rows))):
        print(r['chunk_id'], '|', r['section_type'], '|', r['section'])
        print('   ', r['text'][:220].replace(chr(10), ' / '))


if __name__ == '__main__':
    from dotenv import load_dotenv

    load_dotenv()
    main(sys.argv[1] if len(sys.argv) > 1 else os.environ['CHUNKS_PATH'])