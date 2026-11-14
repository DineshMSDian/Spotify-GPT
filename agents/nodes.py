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


def _extract_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get('type') == 'text':
                parts.append(item.get('text', ''))
            elif isinstance(item, str):
                parts.append(item)
        return '\n'.join(p for p in parts if p).strip()
    return str(content)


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
        'the complete user request. If the request combines rankings or comparisons with per-track skip counts, '
        'zero-skip filtering, or other metrics that the selected tool does not return, use request_dynamic_sql. '
        'Use request_dynamic_sql for multi-part questions that require aggregating several metrics per track, '
        'analyzing which tracks play immediately after a named track, or describing a custom listening pattern; do not '
        'substitute a top-tracks-only result for the full request.\n\n'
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


def generate_sql_with_context(state: SpotifyState) -> dict:
    schema_info = state.schema_info_context
    if not schema_info:
        db = DatabaseUtil()
        try:
            schema_info = db.schema_details()
        finally:
            db.close()

    llm = pick_llm('sql')
    prompt = SQL_GENERATION_PROMPT.format(
        schema_context=SCHEMA_CONTEXT,
        schema_info_context=schema_info,
        guardrail_reason=state.guardrail_reason or 'None',
        enriched_question=state.enriched_question,
    )
    response = llm.invoke(prompt)
    cleaned = clean_sql(_extract_text(response.content))
    return {
        'schema_info_context': schema_info,
        'generated_sql_query': cleaned,
        'route_used': 'dynamic_sql',
    }


def sql_guardrail(state: SpotifyState) -> dict:
    is_valid, cleaned_sql, reason = validate_sql_safety(state.generated_sql_query)
    if not is_valid:
        return {
            'generated_sql_query': cleaned_sql,
            'is_safe': 'No',
            'guardrail_reason': reason,
            'retry_count': state.retry_count + 1,
        }

    llm = pick_llm('judge')
    judge_llm = llm.with_structured_output(JudgeSchema)
    judge_prompt = SQL_JUDGE_PROMPT.format(
        table_name=FULL_TABLE_NAME,
        schema_context=SCHEMA_CONTEXT,
        enriched_question=state.enriched_question,
        generated_sql_query=cleaned_sql,
    )
    try:
        judge_result = judge_llm.invoke(judge_prompt)
    except Exception:
        return {
            'generated_sql_query': cleaned_sql,
            'is_safe': 'No',
            'guardrail_reason': 'The SQL safety judge returned incomplete or invalid output. Regenerate a shorter query and try again.',
            'retry_count': state.retry_count + 1,
        }
    if judge_result.decision == 'No':
        return {
            'generated_sql_query': cleaned_sql,
            'is_safe': 'No',
            'guardrail_reason': judge_result.comments,
            'retry_count': state.retry_count + 1,
        }

    return {
        'generated_sql_query': cleaned_sql,
        'is_safe': 'Yes',
        'guardrail_reason': '',
    }


def execute_readonly_sql(state: SpotifyState) -> dict:
    db = DatabaseUtil()
    try:
        result = db.execute_readonly(state.generated_sql_query)
    except Exception as exc:
        return {
            'is_safe': 'No',
            'guardrail_reason': f'PostgreSQL execution error: {exc}',
            'retry_count': state.retry_count + 1,
            'sql_execution_result': json.dumps({'error': str(exc)}),
        }
    finally:
        db.close()

    return {
        'is_safe': 'Yes',
        'sql_execution_result': json.dumps(result),
    }


def sql_fallback_response(state: SpotifyState) -> dict:
    message = (
        'I could not safely generate a valid read-only query for that request. '
        'Could you rephrase your Spotify listening question with a bit more detail?'
    )
    return {
        'messages': [AIMessage(content=message)],
        'final_response': message,
    }


def generate_response(state: SpotifyState) -> dict:
    llm = pick_llm('response')
    prompt = WRAPPED_RESPONSE_PROMPT.format(
        enriched_question=state.enriched_question,
        route_used=state.route_used or 'predefined_tool',
        sql_execution_result=state.sql_execution_result,
    )
    response = llm.invoke(prompt)
    answer = _extract_text(response.content)
    return {
        'messages': [AIMessage(content=answer)],
        'final_response': answer,
    }
