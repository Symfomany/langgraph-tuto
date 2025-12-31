from devstral_agent.graph_builder import run_graph

if __name__ == "__main__":
    print("LangGraph avec OpenRouter - Devstral 2 + Tavily (benchmarks)")
    content = """
        Créer une liste à puces de points importants concernant les nouveautés
        et performances de Mistral AI (Devstral 2, Vibe Code CLI, benchmarks récents),
        en t'appuyant sur les benchmarks web fournis en contexte.
    """
    response = run_graph(content)
    print("\nRéponse finale :")
    print(response["messages"][-1].content)
    print("\nMarkdown écrit dans Devstral.md")
