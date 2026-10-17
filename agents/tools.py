import json
from langchain_core.tools import tool

from database.configs import DB_SCHEMA, TABLE_NAME
from utils.database import DatabaseUtil

FULL_TABLE = f'{DB_SCHEMA}.{TABLE_NAME}'


def _run_tool_query(query: str, params: tuple | list | None = None) -> str:
    db = DatabaseUtil()
    try:
        result = db.execute_readonly(query, params)
    finally:
        db.close()
    return json.dumps(result)


def _clamp_limit(limit: int) -> int:
    return max(1, min(int(limit), 50))


@tool
def get_overall_listening_summary(year: int | None = None) -> str:
    """Get overall Spotify listening summary: total events, qualified plays, skips, unique tracks, unique artists, total hours, and active days, optionally filtered by year."""
    where_clause = 'WHERE year = %s' if year is not None else ''
    params = (year,) if year is not None else None
    query = f"""
    SELECT
        COUNT(*) AS total_events,
        COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays,
        COUNT(*) FILTER (WHERE is_skipped = true) AS skipped_plays,
        COUNT(DISTINCT spotify_track_uri) FILTER (WHERE qualified_play = true) AS unique_tracks,
        COUNT(DISTINCT artist_name) FILTER (WHERE qualified_play = true AND artist_name IS NOT NULL) AS unique_artists,
        ROUND(COALESCE(SUM(seconds_played) FILTER (WHERE qualified_play = true), 0) / 3600.0, 2) AS total_hours,
        COUNT(DISTINCT local_date) FILTER (WHERE qualified_play = true) AS active_days
    FROM {FULL_TABLE}
    {where_clause}
    """
    return _run_tool_query(query, params)


@tool
def get_top_artists(year: int | None = None, month: int | None = None, metric: str = 'plays', limit: int = 10) -> str:
    """Get top Spotify artists ranked by qualified play count ('plays') or listening hours ('hours'), optionally filtered by year and month."""
    filters = ['qualified_play = true', 'artist_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    if month is not None:
        filters.append('month = %s')
        params.append(month)
    order_col = 'total_hours DESC' if metric.lower() == 'hours' else 'play_count DESC'
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        artist_name,
        COUNT(*) AS play_count,
        COUNT(DISTINCT spotify_track_uri) AS unique_tracks,
        ROUND(SUM(seconds_played) / 3600.0, 2) AS total_hours
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY artist_name
    ORDER BY {order_col}
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_top_tracks(year: int | None = None, month: int | None = None, metric: str = 'plays', limit: int = 10) -> str:
    """Get top Spotify tracks ranked by qualified play count ('plays') or listening minutes ('minutes'/'hours'), optionally filtered by year and month."""
    filters = ['qualified_play = true', 'track_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    if month is not None:
        filters.append('month = %s')
        params.append(month)
    order_col = 'total_minutes DESC' if metric.lower() in ('minutes', 'hours', 'duration') else 'play_count DESC'
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        track_name,
        MAX(artist_name) AS artist_name,
        spotify_track_uri,
        COUNT(*) AS play_count,
        ROUND(SUM(seconds_played) / 60.0, 2) AS total_minutes
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY spotify_track_uri, track_name
    ORDER BY {order_col}
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_top_albums(year: int | None = None, metric: str = 'plays', limit: int = 10) -> str:
    """Get top Spotify albums ranked by qualified play count ('plays') or listening hours ('hours'), optionally filtered by year."""
    filters = ['qualified_play = true', 'album_name IS NOT NULL']
    params: list = []
    if year is not None:
        filters.append('year = %s')
        params.append(year)
    order_col = 'total_hours DESC' if metric.lower() == 'hours' else 'play_count DESC'
    params.append(_clamp_limit(limit))
    where_sql = ' AND '.join(filters)
    query = f"""
    SELECT
        album_name,
        MAX(artist_name) AS artist_name,
        COUNT(*) AS play_count,
        COUNT(DISTINCT spotify_track_uri) AS unique_tracks,
        ROUND(SUM(seconds_played) / 3600.0, 2) AS total_hours
    FROM {FULL_TABLE}
    WHERE {where_sql}
    GROUP BY album_name
    ORDER BY {order_col}
    LIMIT %s
    """
    return _run_tool_query(query, tuple(params))


@tool
def get_yearly_wrapped_summary() -> str:
    """Get a year-by-year Spotify Wrapped summary with qualified plays, hours listened, unique tracks, unique artists, and skip rate for each year."""
    query = f"""
    SELECT
        year,
        COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays,
        COUNT(DISTINCT spotify_track_uri) FILTER (WHERE qualified_play = true) AS unique_tracks,
        COUNT(DISTINCT artist_name) FILTER (WHERE qualified_play = true AND artist_name IS NOT NULL) AS unique_artists,
        ROUND(COALESCE(SUM(seconds_played) FILTER (WHERE qualified_play = true), 0) / 3600.0, 2) AS total_hours,
        ROUND(100.0 * COUNT(*) FILTER (WHERE is_skipped = true) / NULLIF(COUNT(*), 0), 2) AS skip_rate_pct
    FROM {FULL_TABLE}
    GROUP BY year
    ORDER BY year ASC
    """
    return _run_tool_query(query)
