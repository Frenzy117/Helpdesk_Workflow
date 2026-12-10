'''Compare retrieval backends on a question set.

Usage:
  python eval_retrieval.py --backends keyword,local,databricks
  python eval_retrieval.py --backends local --include-all      # keep case studies and appendices
'''
import argparse
from pathlib import Path

import yaml

import retrieval


def first_relevant_rank(results, expect_any):
    for rank, result in enumerate(results, 1):
        section = (result['section'] or '').lower()
        if any(expected.lower() in section for expected in expect_any):
            return rank
    return None


def run(backends, questions, k, exclude):
    summary, ranks_by_backend, unanswerable = {}, {}, {}
    for backend in backends:
        ranks = {}
        for q in questions:
            results = retrieval.search(q['question'], k=k, exclude_types=exclude, backend=backend)
            if q.get('answerable', True):
                ranks[q['id']] = first_relevant_rank(results, q['expect_any'])
            else:
                top_score = results[0]['score'] if results else None
                placeholder = any(r['has_placeholder'] for r in results[:3])
                unanswerable[(q['id'], backend)] = (top_score, placeholder)
        ranks_by_backend[backend] = ranks
        total = max(len(ranks), 1)

        def hit(n):
            return sum(1 for r in ranks.values() if r is not None and r <= n) / total

        mrr = sum(1 / r for r in ranks.values() if r is not None) / total
        summary[backend] = {'hit@1': hit(1), 'hit@3': hit(3), 'hit@' + str(k): hit(k), 'MRR': mrr}
    return summary, ranks_by_backend, unanswerable


def print_report(backends, questions, summary, ranks_by_backend, unanswerable, k):
    metrics = list(next(iter(summary.values())))
    print()
    print('Metric'.ljust(10) + ''.join(b.rjust(14) for b in backends))
    for m in metrics:
        print(m.ljust(10) + ''.join(('%.2f' % summary[b][m]).rjust(14) for b in backends))

    print()
    print('Rank of the first relevant result (- means not found in the top ' + str(k) + ')')
    print('Question'.ljust(62) + ''.join(b.rjust(14) for b in backends))
    for q in questions:
        if not q.get('answerable', True):
            continue
        cells = ''.join(str(ranks_by_backend[b][q['id']] or '-').rjust(14) for b in backends)
        print((q['id'] + ' ' + q['question'])[:60].ljust(62) + cells)

    unanswerable_qs = [q for q in questions if not q.get('answerable', True)]
    if unanswerable_qs:
        print()
        print('Questions with no real answer: top score (+placeholder if a top-3 result has an unfilled value)')
        for q in unanswerable_qs:
            line = (q['id'] + ' ' + q['question'])[:60].ljust(62)
            for b in backends:
                score, placeholder = unanswerable[(q['id'], b)]
                line += (str(score) + (' +placeholder' if placeholder else '')).rjust(20)
            print(line)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--backends', default='keyword,local')
    parser.add_argument('--questions', default='evals/retrieval_questions.yaml')
    parser.add_argument('--k', type=int, default=5)
    parser.add_argument('--include-all', action='store_true', help='do not drop case studies and appendices')
    args = parser.parse_args()

    questions = yaml.safe_load(Path(args.questions).read_text(encoding='utf-8'))
    backends = [b.strip() for b in args.backends.split(',') if b.strip()]
    exclude = () if args.include_all else retrieval.DEFAULT_EXCLUDED
    summary, ranks, unanswerable = run(backends, questions, args.k, exclude)
    print_report(backends, questions, summary, ranks, unanswerable, args.k)


if __name__ == '__main__':
    main()
