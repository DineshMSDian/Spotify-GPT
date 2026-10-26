from pydantic import BaseModel, Field


class HistoryItem(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    history: list[HistoryItem] = Field(default_factory=list)


class ChatResponse(BaseModel):
    answer: str
    status: str
    route_used: str | None = None
    tool_used: str | None = None
    sql_query: str | None = None


class OverviewResponse(BaseModel):
    total_events: int
    qualified_plays: int
    unique_tracks: int
    unique_artists: int
    total_hours: float
    top_artist: str | None = None
    top_track: str | None = None
