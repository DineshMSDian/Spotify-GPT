import os
from urllib.parse import quote_plus
from dotenv import load_dotenv
import pandas as pd
import psycopg
from psycopg import sql

from database.configs import DB_NAME, DB_SCHEMA, TABLE_NAME
from database.data_ingestion import load_files, preprocessing
from database.postgres_schema import FULL_TABLE_NAME, INSERT_INTO_POSTGRES, init_schema

load_dotenv()


def get_wrapped_db_url() -> str:
    wrapped_url = os.getenv('WRAPPED_DATABASE_URL', '').strip()
    if wrapped_url:
        return wrapped_url

    user = quote_plus(os.getenv('USER', 'postgres'))
    password = quote_plus(os.getenv('PASSWORD', ''))
    host = os.getenv('HOST', 'localhost')
    port = os.getenv('PORT', '5432')
    return f'postgresql://{user}:{password}@{host}:{port}/{DB_NAME}'


def ensure_database_exists() -> None:
    user = os.getenv('USER', 'postgres')
    password = os.getenv('PASSWORD', '')
    host = os.getenv('HOST', 'localhost')
    port = os.getenv('PORT', '5432')

    with psycopg.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        dbname='postgres',
        autocommit=True,
    ) as conn:
        with conn.cursor() as cursor:
            cursor.execute('SELECT 1 FROM pg_database WHERE datname = %s', (DB_NAME,))
            if cursor.fetchone() is None:
                cursor.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(DB_NAME)))
                print(f'Created database {DB_NAME}.')


def dataframe_to_rows(df: pd.DataFrame) -> list[tuple]:
    df = df.copy()
    df['occurred_at'] = df['occurred_at'].dt.to_pydatetime()
    df['current_song_streak_started_at'] = df['current_song_streak_started_at'].dt.to_pydatetime()
    df['ms_played'] = df['ms_played'].astype(int)
    df['year'] = df['year'].astype(int)
    df['month'] = df['month'].astype(int)
    df['day'] = df['day'].astype(int)
    df['week_of_month'] = df['week_of_month'].astype(int)
    df['session_position'] = df['session_position'].astype(int)
    df['shuffle_streak'] = df['shuffle_streak'].astype(int)
    df['current_song_streak'] = df['current_song_streak'].astype(int)
    df['current_song_streak_played_ms'] = df['current_song_streak_played_ms'].astype(int)
    return list(df.itertuples(index=False, name=None))


def ingest_data(df: pd.DataFrame, batch_size: int = 1000) -> int:
    ensure_database_exists()
    db_url = get_wrapped_db_url()
    rows = dataframe_to_rows(df)

    with psycopg.connect(db_url) as conn:
        init_schema(conn)
        with conn.cursor() as cursor:
            for i in range(0, len(rows), batch_size):
                cursor.executemany(INSERT_INTO_POSTGRES, rows[i:i + batch_size])
            conn.commit()
            cursor.execute(sql.SQL('SELECT COUNT(*) FROM {}.{}').format(
                sql.Identifier(DB_SCHEMA),
                sql.Identifier(TABLE_NAME),
            ))
            total = cursor.fetchone()[0]

    print(f'Ingestion completed: {total} rows now in {FULL_TABLE_NAME}.')
    return total


def execute_pipeline() -> int:
    raw_df = load_files()
    clean_df = preprocessing(raw_df)
    return ingest_data(clean_df)


if __name__ == '__main__':
    execute_pipeline()
