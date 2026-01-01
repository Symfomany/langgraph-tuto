from langgraph.graph import END, StateGraph
from langsmith import traceable

from .schema import MessageGraph, BENCH, GENERATE, REFLECT, VALIDATE, WRITE_MD, MISTRAL_NEWS, CURRENT_BENCH, MISTRAL_CGU_RAG
from .nodes import (
    benchmarks_node,
    generation_node,
    reflection_node,
    validate_devstral_bench_node,
    write_markdown_node,
    current_llm_benchmarks_node,
    mistral_news_node,
    mistral_cgu_rag_node
)

def build_graph():
    builder = StateGraph(state_schema=MessageGraph)
    builder.add_node(BENCH, benchmarks_node)
    builder.add_node(CURRENT_BENCH, current_llm_benchmarks_node)  # <— important
    builder.add_node(GENERATE, generation_node)
    builder.add_node(REFLECT, reflection_node)
    builder.add_node(VALIDATE, validate_devstral_bench_node)
    builder.add_node(WRITE_MD, write_markdown_node)
    builder.add_node(MISTRAL_NEWS, mistral_news_node)
    builder.add_node(MISTRAL_CGU_RAG, mistral_cgu_rag_node)


    builder.set_entry_point(BENCH)

    def should_continue(state: MessageGraph) -> str:
        """
        Routage après GENERATE.

        - Tant que len(messages) <= 3 : on va sur REFLECT (boucle GENERATE <-> REFLECT).
        - Au-delà : on va sur VALIDATE, puis WRITE_MD puis END.
        """
        if len(state["messages"]) > 3:
            return VALIDATE
        return REFLECT

    builder.add_edge(BENCH, GENERATE)
    builder.add_conditional_edges(
        GENERATE,
        should_continue,
        {REFLECT: REFLECT, VALIDATE: VALIDATE},
    )
    builder.add_edge(REFLECT, GENERATE)
    builder.add_edge(VALIDATE, MISTRAL_CGU_RAG)
    builder.add_edge(MISTRAL_CGU_RAG, CURRENT_BENCH)
    builder.add_edge(CURRENT_BENCH, MISTRAL_NEWS)
    builder.add_edge(MISTRAL_NEWS, WRITE_MD)
    builder.add_edge(WRITE_MD, END)

    return builder.compile()

graph = build_graph()

print(graph.get_graph().draw_mermaid())
graph.get_graph().print_ascii()

@traceable(name="run_graph")
def run_graph(initial_content: str) -> dict:
    """Point d'entrée traceable pour exécuter le graphe avec un message initial."""
    from langchain_core.messages import HumanMessage

    inputs = {"messages": [HumanMessage(content=initial_content)]}
    return graph.invoke(inputs)
