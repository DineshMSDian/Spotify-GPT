from database.configs import DB_SCHEMA, INSERT_COLS, TABLE_NAME

FULL_TABLE_NAME = f'{DB_SCHEMA}.{TABLE_NAME}'

CREATE_SCHEMA_SQL = f'CREATE SCHEMA IF NOT EXISTS {DB_SCHEMA}'

CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {FULL_TABLE_NAME} (
    event_hash TEXT PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    local_date DATE NOT NULL,
    year SMALLINT NOT NULL CHECK (year BETWEEN 2000 AND 2100),
    month SMALLINT NOT NULL CHECK (month BETWEEN 1 AND 12),
    day SMALLINT NOT NULL CHECK (day BETWEEN 1 AND 31),
    week_of_month SMALLINT NOT NULL CHECK (week_of_month BETWEEN 1 AND 5),
    time_of_day TEXT NOT NULL CHECK (time_of_day IN ('morning', 'afternoon', 'evening', 'night')),
    day_type TEXT NOT NULL CHECK (day_type IN ('weekday', 'weekend')),
    track_name TEXT,
    artist_name TEXT,
    album_name TEXT,
    spotify_track_uri TEXT NOT NULL,
    ms_played INTEGER NOT NULL CHECK (ms_played >= 0),
    seconds_played NUMERIC(10,2) GENERATED ALWAYS AS (ROUND(ms_played / 1000.0, 2)) STORED,
    qualified_play BOOLEAN NOT NULL,
    is_skipped BOOLEAN NOT NULL,
    reason_start TEXT NOT NULL,
    reason_end TEXT NOT NULL,
    shuffle BOOLEAN NOT NULL,
    listening_mode TEXT NOT NULL CHECK (listening_mode IN ('user_search', 'shuffle', 'sequential')),
    session_id TEXT NOT NULL,
    session_position INTEGER NOT NULL CHECK (session_position >= 1),
    shuffle_streak INTEGER NOT NULL CHECK (shuffle_streak >= 0),
    current_song_streak INTEGER NOT NULL CHECK (current_song_streak >= 1),
    current_song_streak_started_at TIMESTAMPTZ NOT NULL,
    current_song_streak_played_ms BIGINT NOT NULL CHECK (current_song_streak_played_ms >= 0),
    CHECK (event_hash ~ '^[0-9a-f]{{64}}$')
)
"""

INDEX_STATEMENTS = [
    f'CREATE INDEX IF NOT EXISTS {TABLE_NAME}_occurred_at_idx ON {FULL_TABLE_NAME} (occurred_at DESC)',
    f'CREATE INDEX IF NOT EXISTS {TABLE_NAME}_year_idx ON {FULL_TABLE_NAME} (year)',
    f'CREATE INDEX IF NOT EXISTS {TABLE_NAME}_artist_idx ON {FULL_TABLE_NAME} (artist_name)',
    f'CREATE INDEX IF NOT EXISTS {TABLE_NAME}_track_name_idx ON {FULL_TABLE_NAME} (track_name)',
    f'CREATE INDEX IF NOT EXISTS {TABLE_NAME}_mode_idx ON {FULL_TABLE_NAME} (listening_mode)',
    f'CREATE INDEX IF NOT EXISTS {TABLE_NAME}_track_time_idx ON {FULL_TABLE_NAME} (spotify_track_uri, occurred_at DESC)',
    f'CREATE INDEX IF NOT EXISTS {TABLE_NAME}_session_pos_idx ON {FULL_TABLE_NAME} (session_id, session_position)',
]

INSERT_COLUMNS_SQL = ', '.join(INSERT_COLS)
INSERT_PLACEHOLDERS_SQL = ', '.join(['%s'] * len(INSERT_COLS))

INSERT_INTO_POSTGRES = f"""
INSERT INTO {FULL_TABLE_NAME} (
    {INSERT_COLUMNS_SQL}
)
VALUES (
    {INSERT_PLACEHOLDERS_SQL}
)
ON CONFLICT (event_hash) DO NOTHING
"""


def init_schema(conn) -> None:
    with conn.cursor() as cursor:
        cursor.execute(CREATE_SCHEMA_SQL)
        cursor.execute(CREATE_TABLE_SQL)
        for stmt in INDEX_STATEMENTS:
            cursor.execute(stmt)
    conn.commit()
