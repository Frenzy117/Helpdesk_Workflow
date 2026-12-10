import os
import time

from databricks.ai_search.client import AISearchClient
from dotenv import load_dotenv

load_dotenv()

SOURCE_TABLE = os.environ['DATABRICKS_SOURCE_TABLE']
ENDPOINT = os.environ['DATABRICKS_ENDPOINT']
INDEX = os.environ['DATABRICKS_INDEX']
EMBEDDING_MODEL = os.environ['DATABRICKS_EMBEDDING_MODEL']

client = AISearchClient(
    workspace_url=os.environ['DATABRICKS_HOST'],
    personal_access_token=os.environ['DATABRICKS_TOKEN'],
)

existing = client.list_endpoints().get('endpoints', [])
if any(e.get('name') == ENDPOINT for e in existing):
    print('Endpoint already exists, reusing it.')
else:
    print('Creating endpoint. This can take several minutes...')
    client.create_endpoint_and_wait(name=ENDPOINT, endpoint_type='STANDARD')

if client.index_exists(endpoint_name=ENDPOINT, index_name=INDEX):
    print('Index already exists, reusing it.')
    index = client.get_index(endpoint_name=ENDPOINT, index_name=INDEX)
else:
    print('Creating index...')
    index = client.create_delta_sync_index(
        endpoint_name=ENDPOINT,
        source_table_name=SOURCE_TABLE,
        index_name=INDEX,
        pipeline_type='TRIGGERED',
        primary_key='chunk_id',
        embedding_source_column='text',
        embedding_model_endpoint_name=EMBEDDING_MODEL,
    )
    index.wait_until_ready(verbose=True)

try:
    index.sync()
except Exception as exc:       # a sync may already be running after a fresh index creation
    print('Sync not started:', exc)

print('Waiting for indexing to finish...')
last = -1
for _ in range(60):
    status = index.describe().get('status', {})
    rows = status.get('indexed_row_count', 0)
    print('  state:', status.get('detailed_state'), '| indexed rows:', rows)
    if rows and rows == last and status.get('ready'):
        break
    last = rows
    time.sleep(10)
print('Done. Indexed rows:', last)