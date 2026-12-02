from pathlib import Path

from mcp.server.mcpserver import MCPServer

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
def search_policy_docs(query: str) -> dict:
    '''Search company policy documents (remote work, leave, IT Security) and return the best matching practices.'''
    words = {w.strip('.,?!').lower() for w in query.split()} - STOP_WORDS
    scored = []
    for doc, text in load_chunks():
        lowered = text.lower()
        score = sum(1 for w in words if w and w in lowered)
        if score:
            scored.append((score,doc,text))
    scored.sort(reverse=True)
    if not scored:
        return {'success': False, 'error': 'No matching policy passage found.'}
    return {'success': True, 'results': [{'document': d, 'passage': t} for _, d, t in scored[:3]]}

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