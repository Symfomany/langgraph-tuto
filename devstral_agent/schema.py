from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class MessageGraph(TypedDict):
    """Schéma d'état pour le graphe de messages."""
    messages: Annotated[list[BaseMessage], add_messages]

BENCH = "benchmarks"
GENERATE = "generate"
REFLECT = "reflect"
VALIDATE = "validate_devstral_bench"
WRITE_MD = "write_markdown"
MISTRAL_NEWS = "mistral_news"
MISTRAL_CGU_RAG = "mistral_cgu_rag"
CURRENT_BENCH = "current_bench"      # <— ajoute / garde cette constante
BENCH_TABLES = "bench_tables"
