<div align="center">

# 🎧 Spotify-GPT

### Your Spotify Wrapped, but you can question it.

An **agentic AI, text-to-SQL** project. Ask questions about your Spotify listening history in plain English,
and a LangGraph agent either runs a predefined analytics tool or writes a guarded, read-only SQL query against PostgreSQL to answer.

<br>

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![LangSmith](https://img.shields.io/badge/LangSmith-tracing-F5A623?style=for-the-badge)
![uv](https://img.shields.io/badge/uv-managed-DE5FE9?style=for-the-badge)

<br>

[**Demo**](#-demo) · [**Features**](#-features) · [**Architecture**](#-architecture) · [**Quick start**](#-quick-start) · [**Setup guide**](#-setup-guide) · [**Troubleshooting**](#-troubleshooting)

</div>

---

> [!IMPORTANT]
> Spotify-GPT analyzes the Spotify export **you load into its database**. It does not connect to the Spotify account of whoever is viewing the app. A shared deployment uses one shared dataset, so anyone with access to that deployment can see its listening stats.

## 🎬 Demo

<table>
  <tr>
    <td align="center" width="50%"><b>Streamlit app</b></td>
    <td align="center" width="50%"><b>LangSmith tracing</b></td>
  </tr>
  <tr>
    <td><img src="DEMO/DEMO_1-Streamlit.gif" alt="Spotify-GPT Streamlit demo"></td>
    <td><img src="DEMO/DEMO_2-Langsmith.gif" alt="Spotify-GPT LangSmith tracing demo"></td>
  </tr>
  <tr>
    <td align="center"><a href="DEMO/DEMO_1-Streamlit.mp4">▶ Full video</a></td>
    <td align="center"><a href="DEMO/DEMO_2-Langsmith.mp4">▶ Full video</a></td>
  </tr>
</table>

<sub>The previews are autoplaying GIFs. The original MP4 recordings are linked under each one.</sub>

## ✨ Features

| | Feature | What you get |
| :-: | --- | --- |
| 🎞️ | **Your Wrapped story** | A nine-slide, full-colour story: hours listened, qualified plays, top artist, top five, skip habits, repeat streak, weekday vs weekend, shuffle vs search, and a recap. |
| 💬 | **Ask Wrapped** | A chat view where each answer arrives as its own colour card, with a collapsible panel showing the route, tools and SQL behind it. |
| 🧰 | **Predefined analytics tools** | Read-only tools cover common Wrapped questions such as rankings, skip patterns, repeat streaks and song transitions. |
| 🛡️ | **Guarded dynamic SQL** | Custom and multi-part questions go through generated `SELECT` queries that are checked by SQL AST rules and an LLM judge, then run in a read-only transaction. |
| 🔁 | **Self-correcting retries** | Invalid or failing queries are retried up to two times before a graceful fallback answer. |
| 🔍 | **Observability** | FastAPI chat requests are traced to LangSmith when tracing is configured. |
| 🧠 | **Session memory** | Conversation history is kept for the current Streamlit session. |

### 💡 Things you can ask

| Category | Example |
| --- | --- |
| Summary | *Give me my overall Spotify Wrapped summary* |
| Rankings | *Who were my top 5 artists in 2024 by listening hours?* |
| Skips | *Which time of day do I skip songs the most?* |
| Streaks | *What is my longest repeat streak on a single song?* |
| Habits | *Compare my weekday vs weekend listening habits* |
| Modes | *How much did I listen in shuffle vs user_search mode?* |

> [!NOTE]
> In this project, a **qualified play** is more than 30 seconds listened. `is_skipped` currently means the event was *not* qualified (30 seconds or less), so read skip counts with that definition in mind.

## 🏗️ Architecture

### How a question becomes an answer

This is the same graph you see in LangSmith and LangGraph Studio. Solid arrows always happen; dotted arrows are the agent's decisions.

```mermaid
flowchart TD
    START([__start__])
    ENRICH[enrich_and_guardrail]
    ROUTER[agent_router]
    PREDEFINED[run_predefined_tool]
    SQL[generate_sql_with_context]
    GUARD[sql_guardrail]
    EXEC[execute_readonly_sql]
    RESPONSE[generate_response]
    FALLBACK[sql_fallback_response]
    END([__end__])

    START --> ENRICH
    ENRICH -.-> ROUTER
    ENRICH -.->|off-topic| FALLBACK
    ROUTER -.-> PREDEFINED
    ROUTER -.-> SQL
    PREDEFINED --> RESPONSE
    SQL --> GUARD
    GUARD -.->|safe| EXEC
    GUARD -.->|unsafe, retry| SQL
    GUARD -.->|retry limit| FALLBACK
    EXEC -.->|success| RESPONSE
    EXEC -.->|error, retry| SQL
    EXEC -.->|retry limit| FALLBACK
    RESPONSE --> END
    FALLBACK --> END

    classDef edge fill:#e5e5e5,stroke:#333,color:#111;
    classDef guard fill:#eef8e9,stroke:#6cba45,color:#245a21;
    classDef route fill:#e7f6fa,stroke:#13a8b5,color:#075761;
    classDef tool fill:#f3f8e6,stroke:#7cb342,color:#33521a;
    classDef sql fill:#fff0f0,stroke:#e0405a,color:#7f1d2d;
    classDef check fill:#e8f3fd,stroke:#4a90d9,color:#1a4a7a;
    classDef run fill:#fdeeea,stroke:#e0533a,color:#7f2117;
    classDef answer fill:#e6f9fa,stroke:#4dc9d1,color:#0b5a60;
    classDef fallback fill:#e8eaf9,stroke:#3f4bd1,color:#1f2780;
    class START,END edge;
    class ENRICH guard;
    class ROUTER route;
    class PREDEFINED tool;
    class SQL sql;
    class GUARD check;
    class EXEC run;
    class RESPONSE answer;
    class FALLBACK fallback;
```

**In short:** the agent first checks the question is about your Spotify data, then either runs a predefined analytics tool or writes SQL. Generated SQL is checked by `sql_guardrail` (SQL AST rules plus an LLM judge) and only then runs in a read-only transaction. Unsafe or failing queries are retried up to two times before `sql_fallback_response` steps in.

### From Spotify export to the app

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

### What the UI calls

```mermaid
sequenceDiagram
    actor You
    participant UI as Streamlit UI
    participant API as FastAPI
    participant Agent as LangGraph agent
    participant DB as PostgreSQL

    You->>UI: Open the app
    UI->>API: GET /overview
    API->>DB: aggregate stats
    API-->>UI: hours, plays, tracks, top artist
    You->>UI: Ask a question
    UI->>API: POST /chat (question + history)
    API->>Agent: run graph
    Agent->>DB: read-only query
    Agent-->>API: answer, route, tools, SQL
    API-->>UI: response
    UI-->>You: colour answer card
```

| Endpoint | Purpose |
| --- | --- |
| `GET /` | API and database status check |
| `GET /overview` | All-time stats for the Wrapped story and the Ask tiles |
| `POST /chat` | Ask a question; returns the answer plus route, tool and SQL details |
| `GET /docs` | Interactive API documentation |

## ⚡ Quick start

Already have PostgreSQL running and your Spotify JSON files in `data/raw/`? Then this is the whole thing.

```powershell
Copy-Item .env.example .env                      # then edit .env with your keys and DB settings
uv sync                                          # install dependencies
uv run python -m database.ingest_to_postgres     # load your history into PostgreSQL
uv run uvicorn api.main:app --reload             # terminal 1: API on http://127.0.0.1:8000
uv run streamlit run ui/app.py                   # terminal 2: UI on http://localhost:8501
```

New here? The full walkthrough is below.

## 🧭 Setup guide

```mermaid
flowchart LR
    A[1 Get data] --> B[2 Configure] --> C[3 Install] --> D[4 Ingest] --> E[5 Start API] --> F[6 Start UI]
```

### Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- PostgreSQL running locally or reachable from this machine
- An Anthropic API key **or** an OpenRouter API key
- A LangSmith API key, if you want remote tracing
- Spotify Extended Streaming History JSON files

### 1. Get your Spotify listening data

1. Sign in to Spotify in a browser and open [Account Privacy](https://www.spotify.com/account/privacy/).
2. Find **Download your data** and request **Extended Streaming History**. This is the lifetime package; Spotify's standard Streaming History covers only the past year. Spotify's [data export guide](https://support.spotify.com/article/understanding-your-data/) explains the fields.
3. Wait for Spotify's email saying the archive is ready, then download the ZIP.
4. Extract the ZIP locally.
5. Copy the audio history JSON files into the project:

   ```text
   data/
   └── raw/
       ├── Streaming_History_Audio_2022.json
       ├── Streaming_History_Audio_2023.json
       ├── Streaming_History_Audio_2024.json
       ├── Streaming_History_Audio_2025.json
       └── Streaming_History_Audio_2026.json
   ```

> [!TIP]
> The loader expects exactly these filenames, as listed in `database/configs.py`. If Spotify gives you different names or splits a year into several files, update the `FILES` list there. Keep the JSON contents unchanged.

> [!WARNING]
> Never upload your Spotify archive to this repository or commit it to Git. It contains detailed personal listening history.

### 2. Configure the project

From the repository root, copy the environment template:

```powershell
Copy-Item .env.example .env
```

Then edit `.env`:

| Setting | What to put there |
| --- | --- |
| `OPENROUTER_API_KEY` or `ANTHROPIC_API_KEY` | At least one provider key for the models |
| `OPENROUTER_*_MODEL` / `ANTHROPIC_*_MODEL` | Optional model overrides; defaults are in `utils/llm_pick.py` |
| `DB_USER` | PostgreSQL role, often `postgres` for a local install |
| `DB_PASSWORD` | Password for that role |
| `DB_HOST`, `DB_PORT` | PostgreSQL host and port, usually `localhost` and `5432` |
| `DB_NAME` | Database name to create or use |
| `DB_SCHEMA`, `TABLE_NAME` | Schema and table for listening events |
| `DATABASE_URL` | Optional full PostgreSQL URL; when set, it takes precedence over the `DB_*` credentials |
| `API_URL` | Where the UI finds FastAPI, normally `http://127.0.0.1:8000` |
| `LANGSMITH_TRACING` | Set to `true` to send traces to LangSmith |
| `LANGSMITH_API_KEY` | LangSmith key; leave blank to disable remote tracing |
| `LANGSMITH_PROJECT` | Trace project name, for example `Spotify-GPT` |

The ingestion script creates `DB_NAME` if it does not exist, along with the configured schema and table. The PostgreSQL role must be able to connect to the `postgres` maintenance database and create databases.

> [!CAUTION]
> Keep `.env` private. It holds credentials and is ignored by Git, as are the raw Spotify exports.

### 3. Install dependencies

```powershell
uv sync
```

Run everything with `uv run`; you do not need to activate the virtual environment, which also avoids PowerShell execution-policy problems with `Activate.ps1`.

### 4. Ingest your data into PostgreSQL

Make sure PostgreSQL is running and the JSON files are in `data/raw/`, then run this once, and again whenever you replace or add history files:

```powershell
uv run python -m database.ingest_to_postgres
```

The pipeline loads the configured JSON files, removes duplicate events, derives date, play, skip, session and repeat-streak fields, then creates and populates the table.

### 5. Start the API

```powershell
uv run uvicorn api.main:app --reload
```

Leave this terminal running. The API listens at `http://127.0.0.1:8000`. Check database status at `/` and browse the interactive docs at `/docs`.

### 6. Start the Streamlit UI

In a second terminal:

```powershell
uv run streamlit run ui/app.py
```

Open the URL Streamlit prints, usually `http://localhost:8501`.

### Run order at a glance

| Step | Command |
| :-: | --- |
| 1 | Start PostgreSQL |
| 2 | `uv run python -m database.ingest_to_postgres` |
| 3 | `uv run uvicorn api.main:app --reload` |
| 4 | `uv run streamlit run ui/app.py` |
| 5 | Press **Play my Wrapped**, then ask questions in **Ask Wrapped** |

## 🔍 LangSmith tracing

Remote tracing of Streamlit chats goes through FastAPI. You do **not** need the LangGraph Studio server for it.

1. Set `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY` and `LANGSMITH_PROJECT` in `.env`.
2. Restart FastAPI.
3. Send a new chat message.
4. Open the named project on LangSmith's Tracing page to see the run.

Conversation history is local to the active Streamlit session. It is not stored as a persistent LangGraph thread.

<details>
<summary><b>Optional: inspect the graph in LangGraph Studio</b></summary>

<br>

The repository includes `langgraph.json`. In another terminal, start the local development server:

```powershell
uv run --with "langgraph-cli[inmem]" --with colorama langgraph dev
```

Keep that terminal open and open the Studio URL it prints. This is for direct graph inspection and debugging; the regular Streamlit app only needs FastAPI.

</details>

<details>
<summary><b>Optional: chat from the terminal</b></summary>

<br>

```powershell
uv run python main.py
```

</details>

## 🗂️ Project layout

```text
spotify-gpt/
├── agents/            LangGraph graph, nodes, prompts, tools, and state
├── api/               FastAPI endpoints
├── database/          Spotify JSON ETL, database config, and schema
├── data/raw/          Put your Spotify Extended Streaming History JSON here
├── DEMO/              Autoplay GIF previews and original MP4 recordings
├── ui/                Streamlit application (Wrapped story + Ask Wrapped)
├── utils/             LLM provider selection and database access
├── .env.example       Safe environment-variable template
├── langgraph.json     Local LangGraph Studio graph entry point
└── main.py            Optional terminal chat
```

## 🩺 Troubleshooting

| Symptom | Fix |
| --- | --- |
| `no password supplied` | A non-empty `DATABASE_URL` overrides `DB_USER` and `DB_PASSWORD`. Add the password to that URL, or clear it and use the separate `DB_*` settings. |
| Database creation is denied | Give the PostgreSQL role `CREATEDB` permission, or create `DB_NAME` manually before ingestion. |
| No history files found | Check that every filename in `database/configs.py` exists under `data/raw/` exactly as written. |
| Streamlit says the API is unavailable | Start FastAPI in its own terminal and check `API_URL` in `.env`. |
| No LangSmith traces | Confirm the API key and project name, make sure `LANGSMITH_TRACING=true`, restart FastAPI, and send a new request. |
| PowerShell blocks environment activation | Use the `uv run ...` commands above; activation is not required. |

## 🔒 Privacy

Spotify exports can contain detailed personal listening history. Keep them in the ignored `data/raw/` folder, keep `.env` private, and do not commit either. A deployed app currently uses one database and does not separate data by visitor or provide per-user login.

<div align="center">

<br>

**Built with FastAPI, Streamlit, LangGraph and PostgreSQL.**

</div>