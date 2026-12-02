# Helpdesk Workflow

## Project layout

- `helpdesk/`: application services and domain logic
- `helpdesk/mcp_servers/`: MCP tool servers
- `data/`: SQLite schema, policy documents, saved queries, and local databases
- `evals/`: LLM evaluation cases
- `tests/`: automated tests
- `app.py` and `cli.py`: application entry points

## Run from the workspace root

Initialize and seed the local database:

```sh
python -m backend.helpdesk.seed_data
```

Start the Streamlit app:

```sh
streamlit run backend/app.py
```

Start the command-line chat:

```sh
python -m backend.cli E1001
```

Run the evaluation tests:

```sh
python -m pytest backend/tests/test_evals.py
```

The app uses `backend/data/databases/helpdesk.db` by default. Set `HELPDESK_DB` to override that location. Evaluation tests use a separate database at `backend/data/databases/eval.db` and require `GROQ_API_KEY`.
