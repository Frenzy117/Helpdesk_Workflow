from pathlib import Path

from mcp.server.mcpserver import MCPServer
import json
from ...retrieval import search

from ..database import DATA_DIR, get_connection

POLICY_DIR = DATA_DIR / 'policies'

STOP_WORDS = {'what','is','the','a', 'an', 'of', 'for', 'to', 'do', 'does', 'how', 'many', 'much',
    'can', 'i', 'my', 'we', 'are', 'and', 'or', 'in', 'on', 'at', 'about', 'our', 'company',
}

mcp = MCPServer('Policy')

def load_chunks():
    '''Eaxh bullet line of each policy file is a searchable passage.'''
    chunks = []
    for path in sorted(POLICY_DIR.glob('*.md')):
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#'):
                chunks.append((path.stem, line.lstrip('- ').strip()))
    return chunks

@mcp.tool()
def search_policy_docs(query: str) -> str:
    '''Search company policy documents and return the best matching passages with their source policy and section.
    A passage with has_placeholder set to true contains an unfilled value, so treat that detail as unavailable.'''
    results = search(query, k=5)
    if not results:
        return json.dumps({'success': False, 'error': 'No matching policy passage found.'})
    return json.dumps({'success': True, 'results': [
        {'source': r['section'], 'passage': r['text'], 'score': r['score'],
         'has_placeholder': r['has_placeholder']} for r in results]})

@mcp.tool()
def get_leave_balance(employee_id: str) -> dict:
    '''Return the remaining leave days of an employee for each leave type.'''
    with get_connection() as conn:
        rows = conn.execute('SELECT leave_type, days_remaining FROM leave_balances WHERE employee_id = ?', (employee_id,),).fetchall()
        if not rows:
            return {
                'success': False,
                'error': 'No leave balance found for this employee.'
            }
        return {
            'success': True,
            'balances': [dict(r) for r in rows]
        }

if __name__ == "__main__":
    mcp.run()