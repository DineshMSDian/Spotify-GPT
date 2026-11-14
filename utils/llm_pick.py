import os
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic

load_dotenv()

if not os.getenv('LANGSMITH_API_KEY', '').strip():
    os.environ['LANGSMITH_TRACING'] = 'false'


def _build_anthropic_llm(model: str, max_tokens: int = 2048) -> ChatAnthropic:
    api_key = os.getenv('ANTHROPIC_API_KEY', '').strip()
    api_url = os.getenv('ANTHROPIC_API_URL', 'https://api.anthropic.com').strip()
    return ChatAnthropic(
        model=model,
        anthropic_api_url=api_url,
        anthropic_api_key=api_key,
        temperature=0,
        max_tokens=max_tokens,
    )


def _build_openrouter_llm(model: str, max_tokens: int = 4096) -> ChatAnthropic:
    openrouter_key = os.getenv('OPENROUTER_API_KEY', '').strip()
    base_url = os.getenv('OPENROUTER_ANTHROPIC_BASE_URL', 'https://openrouter.ai/api').strip()
    return ChatAnthropic(
        model=model,
        anthropic_api_url=base_url,
        anthropic_auth_token=openrouter_key,
        anthropic_api_key='',
        temperature=0,
        max_tokens=max_tokens,
    )

# DOnt mees s with this function, give proper models else, output will be unreliable
# did soem experimentaions with open models,, and just put anthropic just because i have some cridts to burn
def pick_llm(level: str) -> ChatAnthropic:
    tier = level.strip().lower()
    anthropic_key = os.getenv('ANTHROPIC_API_KEY', '').strip()
    openrouter_key = os.getenv('OPENROUTER_API_KEY', '').strip()

    if tier in ('low', 'fast', 'judge'):
        max_tokens = 4096 if tier == 'judge' else 1024
        if anthropic_key:
            model = os.getenv('ANTHROPIC_FAST_MODEL', 'claude-haiku-4-5')
            return _build_anthropic_llm(model=model, max_tokens=max_tokens)
        if openrouter_key:
            model = os.getenv('OPENROUTER_FAST_MODEL', 'anthropic/claude-haiku-4.5')
            return _build_openrouter_llm(model=model, max_tokens=max_tokens)

    elif tier in ('medium', 'router', 'response'):
        if openrouter_key:
            model = os.getenv('OPENROUTER_MEDIUM_MODEL', 'anthropic/claude-sonnet-4.5')
            return _build_openrouter_llm(model=model, max_tokens=2048)
        if anthropic_key:
            model = os.getenv('ANTHROPIC_MEDIUM_MODEL', 'claude-sonnet-4-5')
            return _build_anthropic_llm(model=model, max_tokens=2048)

    elif tier in ('high', 'reasoning', 'sql'):
        if openrouter_key:
            model = os.getenv('OPENROUTER_REASONING_MODEL', 'anthropic/claude-sonnet-4.5')
            return _build_openrouter_llm(model=model, max_tokens=4096)
        if anthropic_key:
            model = os.getenv('ANTHROPIC_REASONING_MODEL', 'claude-sonnet-4-5')
            return _build_anthropic_llm(model=model, max_tokens=4096)

    else:
        raise ValueError(f'Unsupported level: {level}')

    raise ValueError('Set ANTHROPIC_API_KEY or OPENROUTER_API_KEY in .env before calling pick_llm()')
