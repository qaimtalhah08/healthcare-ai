"""
LLM setup — Azure OpenAI (gpt-4o-mini) via LangChain.

The whole agent imports `llm` from here, so swapping models or providers
later means editing only this one file.
"""

from langchain_openai import AzureChatOpenAI

from app.config import settings

llm = AzureChatOpenAI(
    azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
    api_key=settings.AZURE_OPENAI_API_KEY,
    azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT,   # e.g. "gpt-4o-mini"
    api_version=settings.AZURE_OPENAI_API_VERSION,
    temperature=0,        # deterministic — important for healthcare workflows
    timeout=30,
    max_retries=2,
)
