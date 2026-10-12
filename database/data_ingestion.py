import hashlib
import json
import pandas as pd

from database.configs import (
    DATA_PATH,
    FILES,
    IST_TZ,
    RENAME_COLS,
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
