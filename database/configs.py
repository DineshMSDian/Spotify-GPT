import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

PROJECT_PATH = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_PATH / 'data' / 'raw'
DATA_PROCESSED = PROJECT_PATH / 'data' / 'processed'

DB_NAME = os.getenv('DB_NAME')
DB_SCHEMA = os.getenv('DB_SCHEMA')
TABLE_NAME = os.getenv('TABLE_NAME')

FILES = [
    'Streaming_History_Audio_2022.json',
    'Streaming_History_Audio_2023.json',
    'Streaming_History_Audio_2024.json',
    'Streaming_History_Audio_2025.json',
    'Streaming_History_Audio_2026.json',
]

IST_TZ = 'Asia/Kolkata'

QUALIFIED_MS_THRESHOLD = 30000
SESSION_GAP_MINUTES = 30
SESSION_BREAK_STARTS = {'appload', 'reconnect'}
SESSION_BREAK_ENDS = {'logout', 'unexpected-exit', 'unexpected-exit-while-paused'}
USER_SEARCH_STARTS = {'clickrow', 'playbtn'}

RENAME_COLS = {
    'master_metadata_track_name': 'track_name',
    'master_metadata_album_artist_name': 'artist_name',
    'master_metadata_album_album_name': 'album_name',
}

INSERT_COLS = [
    'event_hash',
    'occurred_at',
    'local_date',
    'year',
    'month',
    'day',
    'week_of_month',
    'time_of_day',
    'day_type',
    'track_name',
    'artist_name',
    'album_name',
    'spotify_track_uri',
    'ms_played',
    'qualified_play',
    'is_skipped',
    'reason_start',
    'reason_end',
    'shuffle',
    'listening_mode',
    'session_id',
    'session_position',
    'shuffle_streak',
    'current_song_streak',
    'current_song_streak_started_at',
    'current_song_streak_played_ms',
]
