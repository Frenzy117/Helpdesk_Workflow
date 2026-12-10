import re
import statistics
from pathlib import Path

import docx
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

HEADERS = [('#', 'h1'), ('##', 'h2'), ('###', 'h3')]
header_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=HEADERS)
size_splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=150)

TITLE_META = re.compile(r'[(]\s*([A-Za-z]{2})\s*,\s*([0-9]{4}-[0-9]{2})')
QUESTION = re.compile(r'^[0-9]+[.]\s+(.+[?])\s*$')
META_LINE = re.compile(r'^(Version|Company|Region):', re.IGNORECASE)
PLACEHOLDER = re.compile(r'[\[][A-Za-z][A-Za-z ]+[\]]')   # for example [Hotline Number]
COMPANY_NAME = 'Sierra Corp'   # replaces [Company Name]; change it to your fictional company


def docx_to_markdown(path):
    '''Return (markdown_text, language, version). The files carry markdown markers as literal text.'''
    d = docx.Document(path)
    language, version = 'en', None
    lines = []
    for p in d.paragraphs:
        text = p.text.strip()
        if p.style.name.startswith('Heading 1'):
            m = TITLE_META.search(text)
            if m:
                language, version = m.group(1).lower(), m.group(2)
            continue                      # the real title repeats as a literal # line
        if not text or text == '---':
            lines.append('')
            continue
        text = text.replace('**', '').replace('[Company Name]', COMPANY_NAME)
        if p.style.name == 'List Bullet' and not text.startswith('- '):
            text = '- ' + text
        lines.append(text)
    return '\n'.join(lines), language, version


def section_type(path_text):
    t = path_text.lower()
    for key, label in [('faq', 'faq'), ('case stud', 'case_study'), ('form', 'form'),
                       ('appendix', 'appendix'), ('definition', 'definition')]:
        if key in t:
            return label
    return 'policy'


def faq_pairs(body):
    '''Turn a FAQ section into one (question, answer) pair per entry.'''
    pairs, question, answer = [], None, []
    for line in body.split('\n'):
        line = line.strip()
        m = QUESTION.match(line)
        if m:
            if question:
                pairs.append((question, ' '.join(answer)))
            question, answer = m.group(1), []
        elif line and question:
            answer.append(line)
    if question:
        pairs.append((question, ' '.join(answer)))
    return pairs


def chunk_file(path):
    doc_id = Path(path).stem
    md, language, version = docx_to_markdown(path)
    chunks = []
    for section in header_splitter.split_text(md):
        crumbs = ' > '.join(section.metadata[k] for k in ('h1', 'h2', 'h3') if k in section.metadata)
        kind = section_type(crumbs)
        body = section.page_content.strip()
        if not body or kind == 'form':
            continue                      # empty template fields add noise, not answers
        if all(META_LINE.match(line.strip()) for line in body.split('\n') if line.strip()):
            continue                      # the Version / Company / Region block becomes metadata only
        base = {'doc_id': doc_id, 'language': language, 'version': version,
                'section': crumbs, 'section_type': kind}
        if kind == 'faq':
            for q, a in faq_pairs(body):
                chunks.append({**base, 'text': crumbs + '\nQ: ' + q + '\nA: ' + a})
        else:
            for piece in size_splitter.split_text(body):
                chunks.append({**base, 'text': crumbs + '\n' + piece})
    for i, c in enumerate(chunks):
        c['chunk_id'] = doc_id + '-' + str(i).zfill(3)
        c['has_placeholder'] = bool(PLACEHOLDER.search(c['text']))
    return chunks


if __name__ == '__main__':
    import json
    import os
    import sys

    from dotenv import load_dotenv

    load_dotenv()
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else 'data/raw')
    out_path = Path(sys.argv[2] if len(sys.argv) > 2 else os.environ['CHUNKS_PATH'])
    if not out_path.is_absolute():
        out_path = Path(__file__).resolve().parent / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with out_path.open('w', encoding='utf-8') as out:
        for f in sorted(folder.glob('*.docx')):
            chunks = chunk_file(f)
            sizes = [len(c['text']) for c in chunks]
            flagged = sum(c['has_placeholder'] for c in chunks)
            print(f.name, '| chunks:', len(chunks), '| chars min/median/max:',
                  min(sizes), int(statistics.median(sizes)), max(sizes), '| with placeholders:', flagged)
            for c in chunks:
                out.write(json.dumps(c, ensure_ascii=False) + chr(10))
            total += len(chunks)
    print('Wrote', total, 'chunks to', out_path)