from typing import Annotated, Literal
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class InputGuardrailOutput(BaseModel):
    is_spotify_related: bool = Field(..., description='True if the user query is about Spotify listening history data')
    needs_clarification: bool = Field(..., description='True if the query is ambiguous and needs follow-up clarification')
    clarification_question: str = Field(default='', description='Clarification question to ask the user if ambiguous')
    enriched_question: str = Field(default='', description='Enriched, clear version of the Spotify listening question')
    refusal_message: str = Field(default='', description='Polite message if the query is not about Spotify listening data')


class JudgeSchema(BaseModel):
    decision: Literal['Yes', 'No'] = Field(..., description='Yes if safe read-only SELECT query, No otherwise')
    comments: str = Field(..., description='Reason why the SQL query is safe or unsafe')


class SpotifyState(BaseModel):
    messages: Annotated[list[AnyMessage], add_messages] = Field(default_factory=list)
    user_question: str = ''
    enriched_question: str = ''
    is_spotify_related: bool = True
    needs_clarification: bool = False
    route_used: str = ''
    tool_name: str = ''
    pending_tool_calls: list[dict] = Field(default_factory=list)
    schema_info_context: str = ''
    generated_sql_query: str = ''
    is_safe: Literal['Yes', 'No'] = 'Yes'
    guardrail_reason: str = ''
    retry_count: int = 0
    sql_execution_result: str = ''
    final_response: str = ''
