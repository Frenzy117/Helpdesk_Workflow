from pathlib import Path

from backend import retrieval


def test_default_chunks_path_is_independent_of_working_directory(monkeypatch, tmp_path):
    expected_path = Path(retrieval.__file__).resolve().parent / 'data' / 'chunks.jsonl'
    assert retrieval.CHUNKS_PATH == expected_path

    monkeypatch.chdir(tmp_path)
    assert retrieval.load_chunks()


def test_databricks_backend_uses_configured_index_without_legacy_alias(monkeypatch):
    monkeypatch.setenv('DATABRICKS_ENDPOINT', 'endpoint')
    monkeypatch.setenv('DATABRICKS_INDEX', 'catalog.schema.index')
    monkeypatch.delenv('DATABRCIKS_INDEX', raising=False)

    class Client:
        def get_index(self, **kwargs):
            return kwargs

    backend = retrieval.DatabricksBackend(client=Client())

    assert backend.index == {
        'endpoint_name': 'endpoint',
        'index_name': 'catalog.schema.index',
    }
