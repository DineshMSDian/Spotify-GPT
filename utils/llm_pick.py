from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

def pick_llm(level: str) -> ChatOpenAI:

    if level.lower() == 'low':
        llm = ChatOpenAI(model='anthropic/claude-haiku-5.5' ,temperature=0)

    elif level.lower() == 'medium':
        llm = ChatOpenAI(model='openai/gpt-6-luna', temperature=0)

    elif level.lower() == 'high':
        llm = ChatOpenAI(model='openai/gpt-6-luna-pro', temperature=0)

    else:
        raise ValueError(f'unsuppoted value {level}')

    return llm