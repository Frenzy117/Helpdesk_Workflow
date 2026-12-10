import os

from databricks.ai_search.client import AISearchClient
from dotenv import load_dotenv

load_dotenv()
client = AISearchClient(
    workspace_url=os.environ['DATABRICKS_HOST'],
    personal_access_token=os.environ['DATABRICKS_TOKEN'],
    disable_notice=True
)
index = client.get_index(
    endpoint_name=os.environ['DATABRICKS_ENDPOINT'],
    index_name=os.environ['DATABRICKS_INDEX'],
)

COLUMNS = ['chunk_id', 'doc_id', 'section', 'section_type', 'text']
QUESTIONS = [
    'How long does a harassment investigation take?',
    'How soon is my complaint resolved?',
    'How long must I work here before requesting flexible work?',
    'What is the ethics hotline number?',
]

for q in QUESTIONS:
    res = index.similarity_search(query_text=q, columns=COLUMNS, num_results=3)
    print('=== ' + q)
    for row in res['result']['data_array']:
        data = dict(zip(COLUMNS, row[:-1]))
        print(f'  score {row[-1]:.3f} | {data["section"]} [{data["section_type"]}]')
        print('     ', data['text'][:150].replace('\n', ' / '))