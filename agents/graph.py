from langgraph.graph import END, START, StateGraph

from agents.nodes import (
    agent_router,
    enrich_and_guardrail,
    execute_readonly_sql,
    generate_response,
    generate_sql_with_context,
    run_predefined_tool,
    sql_fallback_response,
    sql_guardrail,
)
from agents.schema import SpotifyState


def route_after_input_guardrail(state: SpotifyState) -> str:
    if not state.is_spotify_related or state.needs_clarification:
        return END
    return 'agent_router'


def route_after_agent_router(state: SpotifyState) -> str:
    if state.route_used == 'predefined_tool':
        return 'run_predefined_tool'
    return 'generate_sql_with_context'


def route_after_sql_guardrail(state: SpotifyState) -> str:
    if state.is_safe == 'Yes':
        return 'execute_readonly_sql'
    if state.retry_count < 2:
        return 'generate_sql_with_context'
    return 'sql_fallback_response'


def route_after_execution(state: SpotifyState) -> str:
    if state.is_safe == 'Yes':
        return 'generate_response'
    if state.retry_count < 2:
        return 'generate_sql_with_context'
    return 'sql_fallback_response'


def build_graph():
    graph = StateGraph(SpotifyState)

    graph.add_node('enrich_and_guardrail', enrich_and_guardrail)
    graph.add_node('agent_router', agent_router)
    graph.add_node('run_predefined_tool', run_predefined_tool)
    graph.add_node('generate_sql_with_context', generate_sql_with_context)
    graph.add_node('sql_guardrail', sql_guardrail)
    graph.add_node('execute_readonly_sql', execute_readonly_sql)
    graph.add_node('sql_fallback_response', sql_fallback_response)
    graph.add_node('generate_response', generate_response)

    graph.add_edge(START, 'enrich_and_guardrail')
    graph.add_conditional_edges(
        'enrich_and_guardrail',
        route_after_input_guardrail,
        {END: END, 'agent_router': 'agent_router'},
    )
    graph.add_conditional_edges(
        'agent_router',
        route_after_agent_router,
        {
            'run_predefined_tool': 'run_predefined_tool',
            'generate_sql_with_context': 'generate_sql_with_context',
        },
    )
    graph.add_edge('run_predefined_tool', 'generate_response')
    graph.add_edge('generate_sql_with_context', 'sql_guardrail')
    graph.add_conditional_edges(
        'sql_guardrail',
        route_after_sql_guardrail,
        {
            'execute_readonly_sql': 'execute_readonly_sql',
            'generate_sql_with_context': 'generate_sql_with_context',
            'sql_fallback_response': 'sql_fallback_response',
        },
    )
    graph.add_conditional_edges(
        'execute_readonly_sql',
        route_after_execution,
        {
            'generate_response': 'generate_response',
            'generate_sql_with_context': 'generate_sql_with_context',
            'sql_fallback_response': 'sql_fallback_response',
        },
    )
    graph.add_edge('generate_response', END)
    graph.add_edge('sql_fallback_response', END)

    return graph.compile()


spotify_agent = build_graph()
