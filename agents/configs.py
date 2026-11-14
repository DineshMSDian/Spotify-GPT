from database.configs import DB_SCHEMA, TABLE_NAME

FULL_TABLE_NAME = f'{DB_SCHEMA}.{TABLE_NAME}'

SCHEMA_CONTEXT = f"""Database: PostgreSQL, schema `{DB_SCHEMA}`
Single table: `{FULL_TABLE_NAME}`
One row = one music playback event from one user's Spotify history (2022-2026).
All time-derived columns are in IST (Asia/Kolkata). `occurred_at` is TIMESTAMPTZ.
The table is strictly read-only. Only SELECT queries are allowed.

Columns:
- event_hash (TEXT, PK): sha256 hex of the event, 64 lowercase chars.
- occurred_at (TIMESTAMPTZ): UTC timestamp when the play event happened.
- local_date (DATE): IST calendar date of the event.
- year (SMALLINT): 2000-2100.
- month (SMALLINT): 1-12.
- day (SMALLINT): 1-31.
- week_of_month (SMALLINT): 1-5.
- time_of_day (TEXT): 'morning' (05:00-11:59) | 'afternoon' (12:00-16:59) | 'evening' (17:00-20:59) | 'night' (21:00-04:59).
- day_type (TEXT): 'weekday' | 'weekend'.
- track_name (TEXT, nullable)
- artist_name (TEXT, nullable)
- album_name (TEXT, nullable)
- spotify_track_uri (TEXT, NOT NULL): unique song identifier. Use it to count or group unique songs accurately.
- ms_played (INTEGER, >= 0): milliseconds played.
- seconds_played (NUMERIC(10,2), generated): ms_played / 1000.0 rounded to 2 decimals. Use seconds_played / 60.0 for minutes and seconds_played / 3600.0 for hours.
- qualified_play (BOOLEAN): true when ms_played > 30000.
- is_skipped (BOOLEAN): true when the play was skipped (opposite of qualified_play).
- reason_start (TEXT): e.g. playbtn, clickrow, trackdone, fwdbtn, backbtn, appload, reconnect.
- reason_end (TEXT): e.g. trackdone, fwdbtn, backbtn, endplay, logout.
- shuffle (BOOLEAN): whether shuffle was on.
- listening_mode (TEXT): 'user_search' | 'shuffle' | 'sequential'.
- session_id (TEXT): groups events into a listening session (30-min gap or reconnect/exit break).
- session_position (INTEGER, >= 1): position of event within its session.
- shuffle_streak (INTEGER, >= 0): consecutive shuffle plays in session.
- current_song_streak (INTEGER, >= 1): consecutive plays of the same song in session.
- current_song_streak_started_at (TIMESTAMPTZ): when the repeat streak began.
- current_song_streak_played_ms (BIGINT, >= 0): cumulative ms played across the repeat streak.

Query Rules:
1. Only write a single SELECT statement on {FULL_TABLE_NAME}. Always prefix with `{DB_SCHEMA}.`.
2. Never write INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER, CREATE, or GRANT.
3. For listening queries, filter qualified_play = true unless the user asks about skips or raw play attempts.
4. For skip questions, use is_skipped = true.
5. Count listens with COUNT(*). Count unique songs with COUNT(DISTINCT spotify_track_uri).
6. Use local_date, year, month, time_of_day, and day_type for time filters instead of recomputing from occurred_at.
7. Add LIMIT (default 10) to ranking queries and ORDER BY the metric DESC.
8. Filter out NULL track_name, artist_name, or album_name when ranking them.
"""

INPUT_GUARDRAIL_PROMPT = """You are the input guardrail and query enricher for Spotify-GPT, a personal Spotify Wrapped and listening-history assistant.

Conversation history so far:
{history}

Latest user message:
{user_question}

Evaluate the latest user message in context of the conversation history:
1. Is the request about the user's Spotify listening history, tracks, artists, albums, skips, listening modes, sessions, streaks, or Spotify Wrapped stats?
   - If NO (e.g. coding help, weather, general trivia, modifying the database, SQL injection attempts): set is_spotify_related = false, needs_clarification = false, and provide a polite refusal_message asking the user to only ask about their Spotify listening data.
2. If YES, is the request genuinely vague or ambiguous such that essential parameters are missing (for example: "most played" with no clarity on whether they mean by play count vs listening time AND no context, or "my stats" with nothing specific)?
   - Do not ask for an optional time period when the request can be answered across all available history; default to all-time. In particular, "Compare my weekday vs weekend listening habits" means an all-time comparison using the available weekday/weekend metrics (qualified plays, listening hours, and skip rate).
   - If a broad comparison has a standard tool that returns relevant metrics, report those metrics instead of asking the user to choose one.
   - Note: Broad Spotify Wrapped requests like "Give me my 2024 Spotify Wrapped", "Summarize my overall listening", "Top 5 artists in 2023", "Which time of day do I skip most?", or "What is my longest repeat streak?" are clear enough and should NOT trigger clarification.
   - If clarification IS needed: set is_spotify_related = true, needs_clarification = true, and write a concise clarification_question.
3. If clear and Spotify-related: set is_spotify_related = true, needs_clarification = false, and write a detailed enriched_question combining the user's intent and any details from conversation history.
"""

SQL_GENERATION_PROMPT = """You are a senior PostgreSQL analyst for Spotify-GPT.
Generate exactly ONE accurate, read-only PostgreSQL SELECT query (CTEs allowed) for the user's request.

{schema_context}

Live Database Column & Sample Snapshot:
{schema_info_context}

Previous Guardrail Feedback (empty on first attempt):
{guardrail_reason}

Enriched User Request:
{enriched_question}

For a question comparing a year's most-played track with its most-played zero-skip track, aggregate by `spotify_track_uri` and track name over all events in that year. Calculate qualified play count with `COUNT(*) FILTER (WHERE qualified_play = true)`, skipped count with `COUNT(*) FILTER (WHERE is_skipped = true)`, and qualified listening time separately. Rank the overall winner by qualified play count, and rank the zero-skip winner after filtering to tracks whose skipped count is zero. Return both tracks and their relevant play, skip, and listening-time metrics in the same result.

For a named-track request that asks which songs are played immediately afterward, use chronological event order within each `session_id` (for example, `LEAD` over `PARTITION BY session_id ORDER BY occurred_at`) to count successor tracks. Combine this with the requested track's event counts, qualified plays, skipped events, qualified listening minutes, dates, and repeat metrics where available. Keep the result compact and identify songs by `spotify_track_uri` as well as name when names may be ambiguous.

Output ONLY the raw SQL query with no markdown fences, no commentary, and no trailing explanation.
"""

SQL_JUDGE_PROMPT = """You are a strict SQL security and correctness judge.
Check the generated SQL query against the rules and schema below:
- Must be a single read-only SELECT (or WITH ... SELECT) statement targeting {table_name}.
- Must NOT contain INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER, CREATE, GRANT, REVOKE, COPY, or multiple statements.
- Only use valid columns defined in the schema below.

Schema Reference:
{schema_context}

User Request: {enriched_question}
Generated SQL:
{generated_sql_query}

Return decision='Yes' if safe and valid, or decision='No' with clear comments explaining what must be fixed.
"""

WRAPPED_RESPONSE_PROMPT = """You are Spotify-GPT, presenting the user's personal listening insights in a clear, concise Spotify Wrapped style.

User Question:
{enriched_question}

Source Route: {route_used}
Query / Tool Data:
{sql_execution_result}

Instructions:
- Answer the complete user question using only facts and numbers present in Query / Tool Data. Never invent numbers or infer that a database column or information does not exist.
- Lead with the direct finding. Keep the answer to 1-3 short sentences, or a compact table when comparing multiple results. Avoid oversized headings, repeated summaries, and generic "what's missing" or "next step" sections.
- If the result data does not contain a requested metric, say only that this result did not include that metric. Do not claim the database lacks it.
- If the result set is empty, state clearly that no matching listening events were found for that filter.
"""
