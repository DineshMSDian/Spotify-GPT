from dotenv import load_dotenv
import os
from langchain_core.messages import HumanMessage, AIMessage

from utils.llm_pick import pick_llm
from agents.schema import SpotifyState, JudgeSchema
from utils.database import DatabaseUtil
from agents.configs import PROMPT

load_dotenv()

def curate_question(state: SpotifyState):

    llm = pick_llm('low')
    response = llm.invoke(f'Your job is to curate the following question in detailed: {state.user_quetion}')
    state.curated_question = AIMessage(content=response.content)
    state.messages = [HumanMessage(content=state.user_quetion)]

    return state

def get_context(state: SpotifyState):

    db_url = os.getenv('DATABASE_URL')
    db_obj = DatabaseUtil(db_url)

    curated_question = state.curated_question
    schema_info_context = db_obj.schema_details(os.getenv('TABLE_NAME'))

    context_prompt = PROMPT.format(curated_question=curated_question, schema_info_context=schema_info_context)

    state.schema_info_context = context_prompt

    return state.schema_info_context

def generate_sql_with_context(state: SpotifyState):

    context_prompt = state.schema_info_context
    
    llm = pick_llm('medium')
    generated_sql_query = llm.invoke(context_prompt)
    state.generated_sql_query = generated_sql_query

    return state.generated_sql_query

def llm_as_judge(state: SpotifyState):

    llm = pick_llm('medium')
    llm_judge = llm.with_structured_output(JudgeSchema)
    llm_judge_response = llm_judge.invoke(f'Your job is to judge the following SQL query: {state.generated_sql_query.content} and check whether it is safe to execute or not, if it is safe then return Yes, if it is not safe then return No with comments')
    decision = llm_judge_response["decision"]
    state.is_safe = decision

    