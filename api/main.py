import asyncio
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import AIMessage, HumanMessage
from langsmith import tracing_context

from agents.graph import spotify_agent
from api.schemas import ChatRequest, ChatResponse, OverviewResponse
from database.configs import DB_SCHEMA, TABLE_NAME
from utils.database import DatabaseUtil

FULL_TABLE = f'{DB_SCHEMA}.{TABLE_NAME}'


def _invoke_traced_agent(agent, agent_input: dict):
    with tracing_context(
        enabled=bool(os.getenv('LANGSMITH_API_KEY', '').strip()),
        project_name=os.getenv('LANGSMITH_PROJECT', 'Spotify-GPT'),
    ):
        return agent.invoke(agent_input)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    db = DatabaseUtil()
    try:
        db.execute_readonly(f'SELECT 1 FROM {FULL_TABLE} LIMIT 1')
        app.state.db_ready = True
    except Exception:
        app.state.db_ready = False
    finally:
        db.close()

    app.state.agent = spotify_agent
    yield
    print('Spotify-GPT API shutting down...')


app = FastAPI(title='Spotify-GPT Wrapped Assistant', version='1.0', lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


@app.get('/')
def health_check():
    return {
        'status': 'Spotify-GPT API is alive',
        'db_ready': getattr(app.state, 'db_ready', False),
    }


@app.get('/overview', response_model=OverviewResponse)
def get_overview():
    db = DatabaseUtil()
    try:
        summary = db.execute_readonly(
            f"""
            SELECT
                COUNT(*) AS total_events,
                COUNT(*) FILTER (WHERE qualified_play = true) AS qualified_plays,
                COUNT(DISTINCT spotify_track_uri) FILTER (WHERE qualified_play = true) AS unique_tracks,
                COUNT(DISTINCT artist_name) FILTER (WHERE qualified_play = true AND artist_name IS NOT NULL) AS unique_artists,
                ROUND(COALESCE(SUM(seconds_played) FILTER (WHERE qualified_play = true), 0) / 3600.0, 2) AS total_hours
            FROM {FULL_TABLE}
            """
        )
        top_artist = db.execute_readonly(
            f"""
            SELECT artist_name
            FROM {FULL_TABLE}
            WHERE qualified_play = true AND artist_name IS NOT NULL
            GROUP BY artist_name
            ORDER BY COUNT(*) DESC
            LIMIT 1
            """
        )
        top_track = db.execute_readonly(
            f"""
            SELECT track_name
            FROM {FULL_TABLE}
            WHERE qualified_play = true AND track_name IS NOT NULL
            GROUP BY spotify_track_uri, track_name
            ORDER BY COUNT(*) DESC
            LIMIT 1
            """
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        db.close()

    row = summary['rows'][0] if summary['rows'] else {}
    return OverviewResponse(
        total_events=int(row.get('total_events', 0) or 0),
        qualified_plays=int(row.get('qualified_plays', 0) or 0),
        unique_tracks=int(row.get('unique_tracks', 0) or 0),
        unique_artists=int(row.get('unique_artists', 0) or 0),
        total_hours=float(row.get('total_hours', 0.0) or 0.0),
        top_artist=top_artist['rows'][0]['artist_name'] if top_artist['rows'] else None,
        top_track=top_track['rows'][0]['track_name'] if top_track['rows'] else None,
    )


@app.post('/chat', response_model=ChatResponse)
async def chat(request: ChatRequest):
    messages = []
    for item in request.history:
        if item.role == 'user':
            messages.append(HumanMessage(content=item.content))
        else:
            messages.append(AIMessage(content=item.content))

    try:
        result = await asyncio.to_thread(
            _invoke_traced_agent,
            app.state.agent,
            {'user_question': request.question, 'messages': messages},
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if not result.get('is_spotify_related', True):
        status = 'rejected'
    elif result.get('needs_clarification', False):
        status = 'clarification'
    else:
        status = 'ok'

    return ChatResponse(
        answer=result.get('final_response', ''),
        status=status,
        route_used=result.get('route_used') or None,
        tool_used=result.get('tool_name') or None,
        sql_query=result.get('generated_sql_query') or None,
    )
