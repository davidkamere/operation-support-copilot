import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv(override=True)


DEFAULT_OPENROUTER_MODEL = 'openai/gpt-4o-mini'
DEFAULT_OPENAI_MODEL = 'gpt-4o-mini'



def make_llm():
    """
    Factory function to initialize the ChatOpenAI model, 
    supporting both OpenRouter and direct OpenAI configurations.
    """
    openrouter_key = os.getenv('OPENROUTER_API_KEY')
    if openrouter_key:
        return ChatOpenAI(
            model=os.getenv('OPENROUTER_MODEL', DEFAULT_OPENROUTER_MODEL),
            base_url='https://openrouter.ai/api/v1',
            api_key=openrouter_key,
        )
    return ChatOpenAI(model=os.getenv('OPENAI_MODEL', DEFAULT_OPENAI_MODEL))
