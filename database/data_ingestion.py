import hashlib
import json
import pandas as pd

from database.configs import (
    DATA_PATH,
    DATA_PROCESSED,
    FILES,
    INSERT_COLS,
    IST_TZ,
    QUALIFIED_MS_THRESHOLD,
    RENAME_COLS,
    SESSION_BREAK_ENDS,
    SESSION_BREAK_STARTS,
    SESSION_GAP_MINUTES,
    USER_SEARCH_STARTS,
)


def compute_event_hash(row: dict) -> str:
    payload = json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def load_files() -> pd.DataFrame:
    print('Loading raw Spotify streaming history JSON files...')
    records = []

    for file in FILES:
        file_path = DATA_PATH / file
        with open(file_path, 'r', encoding='utf-8') as f:
            raw_rows = json.load(f)
        for row in raw_rows:
            row_copy = dict(row)
            row_copy['event_hash'] = compute_event_hash(row)
            records.append(row_copy)

    df = pd.DataFrame(records)
    print(f'Loaded {len(df)} raw events.')
    return df


def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    df['occurred_at'] = pd.to_datetime(df['ts'], utc=True)
    ist_ts = df['occurred_at'].dt.tz_convert(IST_TZ)

    df['local_date'] = ist_ts.dt.date
    df['year'] = ist_ts.dt.year.astype('int16')
    df['month'] = ist_ts.dt.month.astype('int16')
    df['day'] = ist_ts.dt.day.astype('int16')
    df['week_of_month'] = (((df['day'] - 1) // 7) + 1).astype('int16')

    hours = ist_ts.dt.hour
    df['time_of_day'] = 'night'
    df.loc[(hours >= 5) & (hours <= 11), 'time_of_day'] = 'morning'
    df.loc[(hours >= 12) & (hours <= 16), 'time_of_day'] = 'afternoon'
    df.loc[(hours >= 17) & (hours <= 20), 'time_of_day'] = 'evening'

    df['day_type'] = ist_ts.dt.dayofweek.map(lambda d: 'weekend' if d >= 5 else 'weekday')
    return df


def add_playback_features(df: pd.DataFrame) -> pd.DataFrame:
    df['ms_played'] = df['ms_played'].fillna(0).astype('int64').clip(lower=0)
    df['reason_start'] = df['reason_start'].fillna('unknown').astype(str)
    df['reason_end'] = df['reason_end'].fillna('unknown').astype(str)
    df['shuffle'] = df['shuffle'].fillna(False).astype(bool)

    df['qualified_play'] = df['ms_played'] > QUALIFIED_MS_THRESHOLD
    df['is_skipped'] = ~df['qualified_play']

    def resolve_mode(row):
        if row['reason_start'] in USER_SEARCH_STARTS:
            return 'user_search'
        if row['shuffle']:
            return 'shuffle'
        return 'sequential'

    df['listening_mode'] = df.apply(resolve_mode, axis=1)
    return df


def add_session_and_streaks(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values('occurred_at', kind='mergesort').reset_index(drop=True)

    session_ids = []
    session_positions = []
    shuffle_streaks = []
    song_streaks = []
    song_streak_starts = []
    song_streak_ms = []

    gap_seconds = SESSION_GAP_MINUTES * 60
    curr_session_id = ''
    curr_session_pos = 0
    curr_shuffle_streak = 0
    curr_song_streak = 0
    curr_song_start = None
    curr_song_ms = 0
    prev_ts = None
    prev_end = None
    prev_uri = None

    for row in df.itertuples(index=False):
        ts = row.occurred_at
        new_session = (
            prev_ts is None
            or (ts - prev_ts).total_seconds() > gap_seconds # type: ignore
            or row.reason_start in SESSION_BREAK_STARTS
            or prev_end in SESSION_BREAK_ENDS
        )

        if new_session:
            curr_session_id = row.event_hash
            curr_session_pos = 1
            curr_shuffle_streak = 1 if row.shuffle else 0
            curr_song_streak = 1
            curr_song_start = ts
            curr_song_ms = int(row.ms_played)
        else:
            curr_session_pos += 1
            curr_shuffle_streak = curr_shuffle_streak + 1 if row.shuffle else 0

            if row.spotify_track_uri == prev_uri:
                curr_song_streak += 1
                curr_song_ms += int(row.ms_played)
            else:
                curr_song_streak = 1
                curr_song_start = ts
                curr_song_ms = int(row.ms_played)

        session_ids.append(curr_session_id)
        session_positions.append(curr_session_pos)
        shuffle_streaks.append(curr_shuffle_streak)
        song_streaks.append(curr_song_streak)
        song_streak_starts.append(curr_song_start)
        song_streak_ms.append(curr_song_ms)

        prev_ts = ts
        prev_end = row.reason_end
        prev_uri = row.spotify_track_uri

    df['session_id'] = session_ids
    df['session_position'] = session_positions
    df['shuffle_streak'] = shuffle_streaks
    df['current_song_streak'] = song_streaks
    df['current_song_streak_started_at'] = song_streak_starts
    df['current_song_streak_played_ms'] = song_streak_ms
    return df


def preprocessing(df: pd.DataFrame) -> pd.DataFrame:
    print('Running ETL preprocessing for wrapped.playback_events...')
    df = df.dropna(subset=['spotify_track_uri']).copy()
    df = df.drop_duplicates(subset=['event_hash']).reset_index(drop=True)
    df = df.rename(columns=RENAME_COLS)

    df = add_time_features(df)
    df = add_playback_features(df)
    df = add_session_and_streaks(df)
    df = df[INSERT_COLS]

    for col in ['track_name', 'artist_name', 'album_name']:
        df[col] = df[col].where(pd.notna(df[col]), None)

    print(f'Preprocessing finished with {len(df)} clean track events.')
    return df


if __name__ == '__main__':
    raw_df = load_files()
    clean_df = preprocessing(raw_df)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    out_path = DATA_PROCESSED / 'spotify_wrapped.csv'
    clean_df.to_csv(out_path, index=False)
    print(f'Saved processed preview to {out_path}')
