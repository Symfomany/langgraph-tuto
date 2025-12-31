"""
Graphe LangGraph pour retravailler un message marketing/tech sur Devstral 2
en s'appuyant sur :
- OpenRouter (Devstral 2) pour la génération et la réflexion,
- Tavily pour récupérer des benchmarks / métriques LLM récents,
- LangSmith pour la traçabilité,
- Un tool Python pour valider la présence de chiffres et de concurrents,
- Un nœud final qui écrit la sortie finale dans Devstral.md.

Pattern global :
- BENCH     : Tavily récupère des benchmarks / actus LLM (Mistral / Devstral).
- GENERATE  : Devstral rend le message plus friendly (en tenant compte du contexte).
- REFLECT   : Devstral analyse perfs/benchmarks vs autres LLM.
- VALIDATE  : tool Python vérifie qu'il y a des chiffres + concurrents, produit un rapport.
- WRITE_MD  : écrit la sortie finale retravaillée dans Devstral.md.
"""

from typing import TypedDict, Annotated
from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langsmith import traceable
from langchain.tools import tool
from langchain_community.tools.tavily_search import TavilySearchResults

import re
import os
import json

# ---------------------------------------------------------------------------
# Configuration & modèles
# ---------------------------------------------------------------------------

load_dotenv()

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
if not OPENROUTER_API_KEY:
    raise RuntimeError("OPENROUTER_API_KEY manquant dans l'environnement")

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY")
if not TAVILY_API_KEY:
    raise RuntimeError("TAVILY_API_KEY manquant dans l'environnement")

# LLM Devstral via OpenRouter
llm = ChatOpenAI(
    model="mistralai/devstral-2512:free",
    api_key=OPENROUTER_API_KEY,
    base_url=OPENROUTER_BASE_URL,
    temperature=0.7,
    max_tokens=1024,
    default_headers={
        "HTTP-Referer": "https://your-app.com",  # À adapter
        "X-Title": "LangGraph Message Processor",
    },
)

# Outil Tavily pour les benchmarks / actus LLM
tavily_tool = TavilySearchResults(
    max_results=5,
    search_depth="advanced",
    include_answer=True,
    include_raw_content=False,
    include_images=False,
)

# ---------------------------------------------------------------------------
# Schéma d'état et constantes
# ---------------------------------------------------------------------------

class MessageGraph(TypedDict):
    """Schéma d'état pour le graphe de messages."""
    messages: Annotated[list[BaseMessage], add_messages]

BENCH = "benchmarks"
GENERATE = "generate"
REFLECT = "reflect"
VALIDATE = "validate_devstral_bench"
WRITE_MD = "write_markdown"

# ---------------------------------------------------------------------------
# Prompts & chains (utilisent le contexte benchmarks)
# ---------------------------------------------------------------------------

generate_prompt = ChatPromptTemplate.from_template(
    "En t'appuyant sur le contexte de benchmarks ci-dessous, améliore ce message "
    "en le rendant plus sympathique et friendly avec des smileys :\n\n"
    "Contexte benchmarks LLM :\n{context}\n\n"
    "Message de départ :\n{input}"
)

reflect_prompt = ChatPromptTemplate.from_template(
    "Contexte benchmarks LLM :\n{context}\n\n"
    "Analyse ce message et propose des suggestions d'amélioration sur ses "
    "perfs/benchmarks et en le comparant avec d'autres LLM :\n{input}"
)

generate_chain = generate_prompt | llm | StrOutputParser()
reflect_chain = reflect_prompt | llm | StrOutputParser()

# ---------------------------------------------------------------------------
# Tool : validation des benchmarks Devstral
# ---------------------------------------------------------------------------

@tool("devstral_bench_validator")
@traceable(name="devstral_bench_validator")
def devstral_bench_validator(text: str) -> dict:
    """
    Outil concret : contrôle qualité d'un texte qui parle de Devstral 2.
    - Vérifie la présence de chiffres de perfs/benchmarks.
    - Vérifie la présence de modèles concurrents (GPT-4, Claude, etc.).
    - Retourne un rapport structuré.
    """
    has_numbers = bool(re.search(r"\d+(\.\d+)?", text))

    competitors = [
        "gpt-4", "gpt4", "claude", "llama", "llama2", "deepseek", "mistral",
        "falcon", "alpaca", "qwen", "baichuan", "nemotron",
    ]
    found_competitors = [c for c in competitors if c.lower() in text.lower()]

    return {
        "has_numbers": has_numbers,
        "found_competitors": found_competitors,
        "is_valid": has_numbers and bool(found_competitors),
    }

# ---------------------------------------------------------------------------
# Nœuds du graphe
# ---------------------------------------------------------------------------

@traceable(name="benchmarks_node")
def benchmarks_node(state: MessageGraph) -> dict:
    """
    Nœud Tavily :
    - récupère des benchmarks / actus LLM récents (Mistral / Devstral / concurrents),
    - ajoute un message de contexte dans l'historique.
    """
    query = (
        "Mistral AI Devstral 2 benchmarks, performance metrics, "
        "comparisons with GPT-4, Claude, Llama, DeepSeek, Vibe Code CLI, "
        "articles techniques récents"
    )
    results = tavily_tool.invoke({"query": query})

    snippets = []
    for item in results:
        title = item.get("title", "")
        content = item.get("content", "")
        url = item.get("url", "")
        snippets.append(f"- **{title}**\n  {content[:300]}...\n  Source: {url}")

    context_md = (
        "## Contexte benchmarks LLM (Tavily)\n\n"
        "Résultats web récents sur les performances de Mistral / Devstral "
        "et autres LLM :\n\n" + "\n\n".join(snippets)
    )

    msg = HumanMessage(content=context_md)
    return {"messages": state["messages"] + [msg]}

@traceable(name="generation_node")
def generation_node(state: MessageGraph) -> dict:
    """
    Nœud de génération utilisant Devstral 2.
    Utilise le contexte benchmarks (Tavily) + message utilisateur.
    """
    user_message = state["messages"][0].content
    context = "\n\n".join(m.content for m in state["messages"][1:])
    improved = generate_chain.invoke({"input": user_message, "context": context})
    return {"messages": [HumanMessage(content=improved)]}

@traceable(name="reflection_node")
def reflection_node(state: MessageGraph) -> dict:
    """
    Nœud de réflexion utilisant Devstral 2.
    Utilise le même contexte benchmarks pour enrichir l'analyse.
    """
    user_message = state["messages"][0].content
    context = "\n\n".join(m.content for m in state["messages"][1:])
    reflection = reflect_chain.invoke({"input": user_message, "context": context})

    # Tag pour indiquer que c'est la sortie finale retravaillée
    tagged = f"[FINAL_DEVSTRAL]\n{reflection}"
    return {"messages": [HumanMessage(content=tagged)]}

@traceable(name="validate_devstral_bench_node")
def validate_devstral_bench_node(state: MessageGraph) -> dict:
    """
    Nœud de validation :
    - utilise devstral_bench_validator sur le dernier message,
    - ajoute un message de rapport (Markdown) dans l'historique.
    """
    last = state["messages"][-1].content
    result = devstral_bench_validator.invoke({"text": last})

    report_md = [
        "## Rapport de validation benchmarks Devstral 2 (tool)",
        "",
        f"- Contient des chiffres de performance : **{result['has_numbers']}**",
        f"- Modèles concurrents mentionnés : **{', '.join(result['found_competitors']) or 'aucun'}**",
        f"- Contenu globalement valide pour un comparatif : **{result['is_valid']}**",
        "",
        "```",
        json.dumps(result, indent=2, ensure_ascii=False),
        "```",
    ]
    msg = HumanMessage(content="\n".join(report_md))
    return {"messages": state["messages"] + [msg]}

@traceable(name="write_markdown_node")
def write_markdown_node(state: MessageGraph) -> dict:
    """
    Nœud final :
    - récupère le message marqué [FINAL_DEVSTRAL],
    - formate Devstral.md avec uniquement la sortie finale retravaillée.
    """
    final_content = None
    for msg in state["messages"]:
        if isinstance(msg, HumanMessage) and msg.content.startswith("[FINAL_DEVSTRAL]"):
            final_content = msg.content.replace("[FINAL_DEVSTRAL]\n", "", 1)
            break

    if final_content is None:
        final_content = state["messages"][-1].content

    markdown_content = f"""# Devstral 2 – Résultat du graphe

_Message généré par le pipeline LangGraph (Devstral 2 via OpenRouter & Tavily)._

## Sortie finale

{final_content}

Enjoy 😊😊
"""

    output_path = os.path.join(os.path.dirname(__file__), "Devstral.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(markdown_content)

    return {"messages": state["messages"]}

# ---------------------------------------------------------------------------
# Construction du graphe (avec should_continue et boucle GENERATE ↔ REFLECT)
# ---------------------------------------------------------------------------

builder = StateGraph(state_schema=MessageGraph)
builder.add_node(BENCH, benchmarks_node)
builder.add_node(GENERATE, generation_node)
builder.add_node(REFLECT, reflection_node)
builder.add_node(VALIDATE, validate_devstral_bench_node)
builder.add_node(WRITE_MD, write_markdown_node)

# On démarre par le contexte benchmarks Tavily
builder.set_entry_point(BENCH)

def should_continue(state: MessageGraph) -> str:
    """
    Routage après le nœud GENERATE.

    - Tant que l'historique contient <= 3 messages : on boucle sur REFLECT
      (pattern GENERATE -> REFLECT -> GENERATE -> ...).
    - Une fois le seuil dépassé (> 3) : on route vers VALIDATE,
      puis WRITE_MD puis END.
    """
    if len(state["messages"]) > 3:
        return VALIDATE
    return REFLECT

# BENCH -> GENERATE (on enrichit d'abord, puis on génère)
builder.add_edge(BENCH, GENERATE)

# Après GENERATE, on choisit REFLECT ou VALIDATE selon l'historique
builder.add_conditional_edges(
    GENERATE,
    should_continue,
    {REFLECT: REFLECT, VALIDATE: VALIDATE},
)

# REFLECT boucle vers GENERATE tant que should_continue ne bascule pas
builder.add_edge(REFLECT, GENERATE)

# VALIDATE -> WRITE_MD -> END
builder.add_edge(VALIDATE, WRITE_MD)
builder.add_edge(WRITE_MD, END)

graph = builder.compile()

print(graph.get_graph().draw_mermaid())
graph.get_graph().print_ascii()

# ---------------------------------------------------------------------------
# Entrée principale
# ---------------------------------------------------------------------------

@traceable(name="run_graph")
def run_graph(initial_content: str) -> dict:
    """
    Point d'entrée traceable pour exécuter le graphe avec un message initial.
    """
    inputs = {"messages": [HumanMessage(content=initial_content)]}
    return graph.invoke(inputs)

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
