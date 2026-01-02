from langgraph.graph import END, StateGraph
from langsmith import traceable

from .schema import MessageGraph, BENCH, GENERATE, REFLECT, VALIDATE, WRITE_MD, MISTRAL_NEWS, CURRENT_BENCH, MISTRAL_CGU_RAG, MISTRAL_CGU_PLAN, MISTRAL_CGU_RETRIEVE, MISTRAL_CGU_ANSWER, MISTRAL_CGU_CRITIQUE

from .nodes import (
    benchmarks_node,
    generation_node,
    reflection_node,
    validate_devstral_bench_node,
    write_markdown_node,
    current_llm_benchmarks_node,
    mistral_news_node,
     # nouveaux:
    mistral_cgu_plan_node,
    mistral_cgu_retrieve_node,
    mistral_cgu_answer_node,
    mistral_cgu_critique_node,
)

def build_graph():
    builder = StateGraph(state_schema=MessageGraph)

    # --- nœuds existants ---
    builder.add_node(BENCH, benchmarks_node)
    builder.add_node(CURRENT_BENCH, current_llm_benchmarks_node)
    builder.add_node(GENERATE, generation_node)
    builder.add_node(REFLECT, reflection_node)
    builder.add_node(VALIDATE, validate_devstral_bench_node)
    builder.add_node(WRITE_MD, write_markdown_node)
    builder.add_node(MISTRAL_NEWS, mistral_news_node)

    # --- nœuds Self-RAG CGU ---
    builder.add_node(MISTRAL_CGU_PLAN, mistral_cgu_plan_node)
    builder.add_node(MISTRAL_CGU_RETRIEVE, mistral_cgu_retrieve_node)
    builder.add_node(MISTRAL_CGU_ANSWER, mistral_cgu_answer_node)
    builder.add_node(MISTRAL_CGU_CRITIQUE, mistral_cgu_critique_node)

    builder.set_entry_point(BENCH)

    # === boucle GENERATE <-> REFLECT ===
    def should_continue(state: MessageGraph) -> str:
        """
        Routage après GENERATE.

        - Tant que len(messages) <= 3 : on va sur REFLECT (boucle GENERATE <-> REFLECT).
        - Au-delà : on va sur VALIDATE, puis Self-RAG CGU, puis CURRENT_BENCH, NEWS, WRITE_MD, END.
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

    # === pipeline Self-RAG CGU après VALIDATE ===
    builder.add_edge(VALIDATE, MISTRAL_CGU_PLAN)
    builder.add_edge(MISTRAL_CGU_PLAN, MISTRAL_CGU_RETRIEVE)
    builder.add_edge(MISTRAL_CGU_RETRIEVE, MISTRAL_CGU_ANSWER)
    builder.add_edge(MISTRAL_CGU_ANSWER, MISTRAL_CGU_CRITIQUE)

    # condition locale pour boucler ou sortir vers CURRENT_BENCH
    def should_iterate_cgu(state: MessageGraph) -> str:
        scores = state.get("cgu_self_scores", {})
        if scores.get("retrieve_again", False):
            return MISTRAL_CGU_PLAN
        return CURRENT_BENCH

    builder.add_conditional_edges(
        MISTRAL_CGU_CRITIQUE,
        should_iterate_cgu,
        {
            MISTRAL_CGU_PLAN: MISTRAL_CGU_PLAN,
            CURRENT_BENCH: CURRENT_BENCH,
        },
    )

    # === suite finale ===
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
