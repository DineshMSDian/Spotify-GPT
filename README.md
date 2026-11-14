# Spotify-GPT

Ask questions about your Spotify listening history and get personal summaries, rankings, skip patterns, repeat streaks, and song transition stats. Spotify-GPT combines a Streamlit chat UI, a FastAPI service, a LangGraph agent, and PostgreSQL.

> This app analyzes the Spotify export you load into its database. It does not connect to the Spotify account of the person viewing the app. A shared deployment uses one shared dataset, so anyone who can access that deployment can see its listening stats.

## Demos

These previews are animated GIFs, so they autoplay and loop in the README without a click. The original MP4 recordings are linked below each preview.

### Streamlit app

![Spotify-GPT Streamlit demo](DEMO/DEMO_1-Streamlit.gif)

[Open the original Streamlit demo video](DEMO/DEMO_1-Streamlit.mp4)

### LangSmith tracing

![Spotify-GPT LangSmith tracing demo](DEMO/DEMO_2-Langsmith.gif)

[Open the original LangSmith demo video](DEMO/DEMO_2-Langsmith.mp4)

## What it does

- Answers questions over your imported Spotify Extended Streaming History.
- Uses predefined read-only analytics tools for common Wrapped questions.
- Uses a guarded dynamic SQL path for custom comparisons and multi-part questions.
- Shows all-time listening metrics and chat in the Streamlit app.
- Traces FastAPI chat requests to LangSmith when tracing is configured.
- Keeps conversation history for the current Streamlit session.

## Architecture

### Request and agent flow

```mermaid
flowchart TD
    START([Start]) --> ENRICH[enrich_and_guardrail]
    ENRICH -->|Off-topic or clarification| END([End])
    ENRICH -->|Spotify question| ROUTER[agent_router]

    ROUTER -->|Predefined tool| PREDEFINED[run_predefined_tool]
    PREDEFINED --> RESPONSE[generate_response]
    RESPONSE --> END

    ROUTER -->|Custom query| SQL[generate_sql_with_context]
    SQL --> GUARD[sql_guardrail<br/>SQL AST checks + LLM judge]
    GUARD -->|Safe| EXEC[execute_readonly_sql]
    EXEC -->|Success| RESPONSE
    GUARD -->|Unsafe; retry available| SQL
    EXEC -->|Query error; retry available| SQL
    GUARD -->|Retry limit reached| FALLBACK[sql_fallback_response]
    EXEC -->|Retry limit reached| FALLBACK
    FALLBACK --> END

    PREDEFINED -. read-only queries .-> DB[(PostgreSQL)]
    EXEC -. read-only transaction .-> DB
    API[FastAPI /chat] -. traces .-> LANGSMITH[LangSmith]
    API --> ENRICH

    classDef guard fill:#eef8e9,stroke:#6cba45,color:#245a21;
    classDef route fill:#e7f6fa,stroke:#13a8b5,color:#075761;
    classDef sql fill:#fff0ee,stroke:#f06454,color:#7f2117;
    classDef fallback fill:#f0efff,stroke:#7163ec,color:#302982;
    class ENRICH guard;
    class ROUTER,PREDEFINED,RESPONSE route;
    class SQL,GUARD,EXEC sql;
    class FALLBACK fallback;
```

### Spotify data to the app

```mermaid
flowchart LR
    SPOTIFY[Spotify Account Privacy<br/>Extended Streaming History] --> ZIP[Download and extract ZIP]
    ZIP --> JSON[data/raw/<br/>yearly JSON files]
    JSON --> ETL[database.ingest_to_postgres<br/>clean, enrich, deduplicate]
    ETL --> DB[(PostgreSQL<br/>configured database and table)]
    DB --> API[FastAPI]
    API --> GRAPH[LangGraph agent]
    GRAPH --> UI[Streamlit UI]
```

The graph uses predefined tools when they cover the full request. Otherwise it generates a `SELECT`, validates it with SQL checks and an LLM judge, and executes it in a read-only transaction. The SQL path retries invalid queries up to two times before returning a fallback.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- PostgreSQL running locally or reachable from this machine
- An Anthropic API key or an OpenRouter API key
- A LangSmith API key if you want remote tracing
- Spotify Extended Streaming History JSON files

## 1. Get your Spotify listening data

1. Sign in to your Spotify account in a browser and open [Account Privacy](https://www.spotify.com/account/privacy/).
2. Find Spotify's **Download your data** section and request **Extended Streaming History**. This is the lifetime listening-history package; Spotify's standard Streaming History package covers only the past year. See Spotify's [data export guide](https://support.spotify.com/article/understanding-your-data/) for details about the fields in the export.
3. Wait for Spotify's email that the archive is ready, then download the ZIP file.
4. Extract the ZIP locally. Do not upload your archive to this repository or commit it to Git.
5. Copy the audio history JSON files into this project folder:

   ```text
   data/
   └── raw/
       ├── Streaming_History_Audio_2022.json
       ├── Streaming_History_Audio_2023.json
       ├── Streaming_History_Audio_2024.json
       ├── Streaming_History_Audio_2025.json
       └── Streaming_History_Audio_2026.json
   ```

   The loader currently expects those exact filenames, as listed in `database/configs.py`. If Spotify gives you different names or splits a year into multiple files, update the `FILES` list there to match the files you extracted. Keep the JSON contents unchanged.

## 2. Configure the project

Open a terminal in the repository root and copy the environment template:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set:

| Setting | What to put there |
| --- | --- |
| `OPENROUTER_API_KEY` or `ANTHROPIC_API_KEY` | At least one provider key for the models |
| `OPENROUTER_*_MODEL` / `ANTHROPIC_*_MODEL` | Optional model overrides; defaults are in `utils/llm_pick.py` |
| `DB_USER` | PostgreSQL role, often `postgres` for a local install |
| `DB_PASSWORD` | Password for that PostgreSQL role |
| `DB_HOST`, `DB_PORT` | PostgreSQL host and port, usually `localhost` and `5432` |
| `DB_NAME` | Database name to create/use |
| `DB_SCHEMA`, `TABLE_NAME` | Schema and table for listening events |
| `DATABASE_URL` | Optional full PostgreSQL URL; when set, it takes precedence over `DB_*` credentials |
| `LANGSMITH_TRACING` | Set to `true` to send traces to LangSmith |
| `LANGSMITH_API_KEY` | LangSmith API key; leave blank to disable remote tracing |
| `LANGSMITH_PROJECT` | Trace project name, for example `Spotify-GPT` |

The ingestion script creates `DB_NAME` if it does not exist. The PostgreSQL role must be allowed to connect to the `postgres` maintenance database and create databases. It also creates the configured schema and table.

Keep `.env` private. It contains credentials and is ignored by Git. Raw Spotify exports are also ignored by Git.

## 3. Install Python dependencies

From the project root:

```powershell
uv sync
```

You can run commands with `uv run` without activating the virtual environment. That avoids PowerShell execution-policy issues with `Activate.ps1`.

## 4. Ingest Spotify data into PostgreSQL

Make sure PostgreSQL is running and the JSON files are in `data/raw/`. Then run this once (and again whenever you replace or add history files):

```powershell
uv run python -m database.ingest_to_postgres
```

The pipeline loads the configured JSON files, removes duplicate events, derives date, play, skip, session, and repeat-streak fields, then creates/populates the configured PostgreSQL table.

In this project, a **qualified play** means more than 30 seconds listened. `is_skipped` currently means the event was not qualified (30 seconds or less); interpret skip counts using that project definition.

## 5. Start the API

Open a terminal in the project root and run:

```powershell
uv run uvicorn api.main:app --reload
```

Leave this terminal running. The API listens at `http://127.0.0.1:8000`. You can check its database status at `http://127.0.0.1:8000/` and the interactive API docs at `http://127.0.0.1:8000/docs`.

## 6. Start the Streamlit UI

Open a second terminal in the project root and run:

```powershell
uv run streamlit run ui/app.py
```

Open the local URL printed by Streamlit (usually `http://localhost:8501`). The UI uses `API_URL` from `.env`, which should point to the FastAPI service, normally `http://127.0.0.1:8000`.

### Run order at a glance

1. Start PostgreSQL.
2. Ingest the Spotify JSON data (`uv run python -m database.ingest_to_postgres`).
3. Start FastAPI (`uv run uvicorn api.main:app --reload`).
4. Start Streamlit (`uv run streamlit run ui/app.py`).
5. Ask questions in the browser.

## LangSmith tracing

Remote tracing of Streamlit chats goes through FastAPI; you do **not** need the LangGraph Studio server for that. Set `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT` in `.env`, then restart FastAPI. Send a new chat message and view the run in the named project in LangSmith's Tracing page. Existing conversation history is local to the active Streamlit session; it is not stored as a persistent LangGraph thread.

### Optional: inspect the graph in Studio

The repository includes `langgraph.json`. In another terminal, start the local development server:

```powershell
uv run --with "langgraph-cli[inmem]" --with colorama langgraph dev
```

Keep that terminal open and open the Studio URL printed by the command. This is for direct graph inspection and debugging; the regular Streamlit app only needs FastAPI.

## Optional terminal chat

You can run the command-line chat instead of Streamlit:

```powershell
uv run python main.py
```

## Project layout

```text
agents/                 LangGraph graph, nodes, prompts, tools, and state
api/                    FastAPI endpoints
database/               Spotify JSON ETL, database config, and schema
data/raw/                Put Spotify Extended Streaming History JSON here
DEMO/                    Autoplay GIF previews and original MP4 recordings
ui/                     Streamlit application
utils/                  LLM provider selection and database access
.env.example             Safe environment-variable template
langgraph.json           Local LangGraph Studio graph entry point
```

## Troubleshooting

- **`no password supplied`:** If `DATABASE_URL` is non-empty, it overrides `DB_USER` and `DB_PASSWORD`. Add the password to that URL or clear it and use the separate `DB_*` settings.
- **Database creation is denied:** The PostgreSQL role needs `CREATEDB` permission, or create `DB_NAME` manually before ingestion.
- **No history files found:** Check that every filename in `database/configs.py` exists under `data/raw/` exactly as written.
- **Streamlit says the API is unavailable:** Start FastAPI in its own terminal and check `API_URL` in `.env`.
- **No LangSmith traces:** Confirm the API key and project name, ensure `LANGSMITH_TRACING=true`, restart FastAPI, and send a new request.
- **PowerShell blocks environment activation:** Use `uv run ...` commands shown above; activation is not required.

## Privacy

Spotify exports can contain detailed personal listening history. Keep them in the ignored `data/raw/` folder, keep `.env` private, and do not commit either. A deployed app currently uses one database and does not separate data by visitor or provide per-user login.
