# Spotify-GPT 🎧

A conversational **Spotify Wrapped & Listening History AI Assistant** built with **LangGraph**, **LangChain**, **Anthropic Messages API** (via Anthropic & OpenRouter), **Pydantic**, **PostgreSQL**, **FastAPI**, and **Streamlit**.

## Architecture

1. **Input Guardrail & Enricher:** Confirms the query is about your Spotify listening data (rejecting off-topic requests) and asks follow-up clarification if ambiguous before enriching the query.
2. **Agent Router:** Chooses between **20 predefined Spotify Wrapped SQL tools** (artists, tracks, albums, yearly/monthly trends, time-of-day, weekday/weekend, listening modes, skip analytics, repeat & shuffle streaks, sessions, binge days) or **Dynamic SQL** for custom ad-hoc questions.
3. **SQL Guardrail + Reason & Fallback Loop:** Validates dynamic SQL using `sqlglot` AST checks + LLM-as-a-judge (single read-only `SELECT` on `wrapped.playback_events` only). Unsafe/invalid SQL feeds feedback back to the SQL generator (up to 2 retries).
4. **Read-Only Execution & Wrapped Responder:** Executes queries inside `SET TRANSACTION READ ONLY` and presents every answer in a crisp Spotify Wrapped format.

## Database Setup & ETL

1. Copy `.env.example` to `.env` and fill in your `ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY`, PostgreSQL credentials, and optional `LANGSMITH_API_KEY`.
2. Run the ETL ingestion pipeline to populate `spotify_wrapped_agent` (`wrapped.playback_events`):

```bash
uv run python -m database.ingest_to_postgres
```

## Running the Demo

Start the FastAPI backend:

```bash
uv run uvicorn api.main:app --reload
```

Start the Streamlit UI in another terminal:

```bash
uv run streamlit run ui/app.py
```

Or run the terminal CLI:

```bash
uv run python main.py
```
