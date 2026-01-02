from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing import List
from typing import Dict, Any

class MessageGraph(TypedDict):
    """Schéma d'état pour le graphe de messages."""
    messages: Annotated[list[BaseMessage], add_messages]
    cgu_question: str
    cgu_chunks: List[str]
    cgu_metadata: List[dict]
    cgu_self_scores: Dict[str, Any]  # ex: {"support": "full|partial|none", "iterate": bool}

BENCH = "benchmarks"
GENERATE = "generate"
REFLECT = "reflect"
VALIDATE = "validate_devstral_bench"
WRITE_MD = "write_markdown"
MISTRAL_NEWS = "mistral_news"
CURRENT_BENCH = "current_bench"      # <— ajoute / garde cette constante
BENCH_TABLES = "bench_tables"
MISTRAL_CGU_RAG = "mistral_cgu_rag"

MISTRAL_CGU_PLAN = "mistral_cgu_plan"
MISTRAL_CGU_RETRIEVE = "mistral_cgu_retrieve"
MISTRAL_CGU_ANSWER = "mistral_cgu_answer"
MISTRAL_CGU_CRITIQUE = "mistral_cgu_critique"