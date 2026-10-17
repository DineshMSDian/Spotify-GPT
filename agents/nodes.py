import json
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool

from agents.configs import (
    FULL_TABLE_NAME,
    INPUT_GUARDRAIL_PROMPT,
    SCHEMA_CONTEXT,
    SQL_GENERATION_PROMPT,
    SQL_JUDGE_PROMPT,
    WRAPPED_RESPONSE_PROMPT,
)
from agents.guardrails import clean_sql, validate_sql_safety
from agents.schema import InputGuardrailOutput, JudgeSchema, SpotifyState
from agents.tools import ALL_TOOLS
from utils.database import DatabaseUtil
from utils.llm_pick import pick_llm

TOOL_MAP = {t.name: t for t in ALL_TOOLS}


@tool
def request_dynamic_sql(reason: str) -> str:
    """Use this when none of the 20 predefined Spotify Wrapped tools can answer the user's custom or complex question and a dynamic SQL query is needed."""
    return reason


def _format_history(messages: list) -> str:
    if not messages:
        return 'No previous messages.'
    recent = messages[-6:]
    lines = []
    for msg in recent:
        role = 'User' if isinstance(msg, HumanMessage) else 'Assistant'
        lines.append(f'{role}: {msg.content}')
    return '\n'.join(lines)


def enrich_and_guardrail(state: SpotifyState) -> dict:
    llm = pick_llm('low')
    structured_llm = llm.with_structured_output(InputGuardrailOutput)
    history_text = _format_history(state.messages)
    prompt = INPUT_GUARDRAIL_PROMPT.format(
        history=history_text,
        user_question=state.user_question,
    )
    result = structured_llm.invoke(prompt)

    user_msg = HumanMessage(content=state.user_question)
    if not result.is_spotify_related:
        refusal = result.refusal_message or 'Please ask questions related to your Spotify listening history only.'
        return {
            'messages': [user_msg, AIMessage(content=refusal)],
            'is_spotify_related': False,
            'needs_clarification': False,
            'final_response': refusal,
        }

    if result.needs_clarification:
        clarification = result.clarification_question or 'Could you clarify the time range or metric you want to check?'
        return {
            'messages': [user_msg, AIMessage(content=clarification)],
            'is_spotify_related': True,
            'needs_clarification': True,
            'final_response': clarification,
        }

    return {
        'messages': [user_msg],
        'is_spotify_related': True,
        'needs_clarification': False,
        'enriched_question': result.enriched_question or state.user_question,
    }


def agent_router(state: SpotifyState) -> dict:
    llm = pick_llm('medium').bind_tools(ALL_TOOLS + [request_dynamic_sql])
    router_instruction = (
        'You are the Spotify-GPT agent router. Pick one or more of the 20 predefined tools if they directly answer '
        'the user request. Only call request_dynamic_sql if the question requires custom filtering, joins, grouping, '
        'or metrics not supported by the predefined tools.\n\n'
        f'User Question: {state.enriched_question}'
    )
    response = llm.invoke(router_instruction)
    tool_calls = getattr(response, 'tool_calls', []) or []

    matched_calls = [tc for tc in tool_calls if tc.get('name') in TOOL_MAP]
    if matched_calls:
        return {
            'route_used': 'predefined_tool',
            'pending_tool_calls': matched_calls,
        }

    return {
        'route_used': 'dynamic_sql',
        'pending_tool_calls': [],
    }


def run_predefined_tool(state: SpotifyState) -> dict:
    outputs = []
    tool_names = []
    for tc in state.pending_tool_calls:
        name = tc['name']
        args = tc.get('args', {}) or {}
        tool_fn = TOOL_MAP[name]
        raw_result = tool_fn.invoke(args)
        tool_names.append(name)
        try:
            parsed = json.loads(raw_result)
        except Exception:
            parsed = raw_result
        outputs.append({'tool': name, 'args': args, 'result': parsed})

    return {
        'tool_name': ', '.join(tool_names),
        'sql_execution_result': json.dumps(outputs),
    }
