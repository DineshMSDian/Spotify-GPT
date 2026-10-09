from utils.llm_pick import pick_llm
from agents.schema import SpotifyState

def curate_question(state: SpotifyState):

    llm = pick_llm('low')
    response = llm.invoke(f'Your job is to curate the following question in detailed: {state.user_quetion}')
    state.curated_question = response

    return state.curated_question

def database_context(state: SpotifyState):
    ...