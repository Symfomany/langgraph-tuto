import pytest
from rich import print as rprint
from rich.pretty import Pretty
from devstral_agent.graph_builder import build_graph
from devstral_agent.schema import MessageGraph
from langchain_core.messages import HumanMessage


@pytest.fixture(scope="session")
def cgu_graph():
    # construit UNE FOIS pour toute la session de tests
    return build_graph()

def test_cgu_self_rag_basic(cgu_graph):
    graph = cgu_graph

    state: MessageGraph = {
        "messages": [HumanMessage(content="Quel est l'email de contact de Mistral AI ?")],
        "cgu_question": "",
        "cgu_chunks": [],
        "cgu_metadata": [],
        "cgu_self_scores": {},
    }

    final_state = graph.invoke(state)

    # --- affichage utile en sortie pytest -s ---
    print("\n=== DERNIER MESSAGE DU GRAPH ===")
    last = final_state["messages"][-1]
    rprint(Pretty(last.content[:3000]))

    rprint("\n[bold cyan]=== RAPPORT SELF-RAG ===[/bold cyan]")
    rprint(Pretty(final_state.get("cgu_self_scores", {})))

    # --- assertions pour que le test reste un vrai test ---
    scores = final_state["cgu_self_scores"]
    assert scores.get("support") in {"full", "partial", "none"}
    assert "query" in scores
