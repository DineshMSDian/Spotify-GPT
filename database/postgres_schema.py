# i created the table manually in postgres, but yes i defined this shema here for reference and might be useful in future

POSTGRES_SCHEMA = {
    'ts': 'TIMESTAMPTZ NOT NULL',
    'time': 'TIME',
    'hour': 'SMALLINT',
    'date': 'DATE',
    'month': 'SMALLINT',
    'day_of_week': 'TEXT',
    'day': 'SMALLINT',
    'month_name': 'TEXT',
    'year': 'SMALLINT',
    'ms_played': 'INTEGER NOT NULL',
    'duration_minutes': 'DOUBLE PRECISION',
    'track_name': 'TEXT',
    'artist_name': 'TEXT',
    'album_name': 'TEXT',
    'track_uri': 'TEXT',
    'reason_start': 'TEXT',
    'reason_end': 'TEXT',
    'shuffle': 'BOOLEAN',
    'skipped': 'BOOLEAN',
    'offline': 'BOOLEAN',
    'offline_timestamp': 'BIGINT'
}

INSERT_INTO_POSTGRES = """
INSERT INTO spotify_listening (
    ts,
    time,
    hour,
    date,
    month,
    day_of_week,
    day,
    month_name,
    year,
    ms_played,
    duration_minutes,
    track_name,
    artist_name,
    album_name,
    track_uri,
    reason_start,
    reason_end,
    shuffle,
    skipped,
    offline,
    offline_timestamp
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s
);

"""