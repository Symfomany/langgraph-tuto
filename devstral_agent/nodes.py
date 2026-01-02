from langchain_core.messages import HumanMessage
from langsmith import traceable
import json
import os

from .schema import MessageGraph
from .config import tavily_tool
from .prompts import generate_chain, reflect_chain
from .tools import devstral_bench_validator
from .llm_stats_playwright import fetch_llm_stats_table_playwright
from .rag_mistral_cgu import build_rag_chain
from .config import llm  # ou llm_cgu si tu as un LLM dédié
from langchain_core.messages import AIMessage
from .rag_mistral_cgu import build_retriever


@traceable(name="benchmarks_node")
def benchmarks_node(state: MessageGraph) -> dict:
    """Récupère des benchmarks / actus LLM récents via Tavily."""
    query = (
        "Mistral AI Devstral 2 benchmarks, performance metrics, "
        "comparisons with GPT-4, Claude, Llama, DeepSeek, Vibe Code CLI, "
        "articles techniques récents"
    )
    results = tavily_tool.invoke({"query": query})
    
     # Normaliser le format de results :
    # - soit c'est une liste de dicts,
    # - soit un dict unique,
    # - soit une string.
    if isinstance(results, str):
        # on l'enveloppe dans un pseudo-item
        items = [{"title": "", "content": results}]
    elif isinstance(results, dict):
        # certains clients retournent {"answer": "...", "results": [...]}
        if "results" in results and isinstance(results["results"], list):
            items = results["results"]
        else:
            items = [results]
    elif isinstance(results, list):
        items = results
    else:
        items = []

    snippets = []
    for item in results:
        if isinstance(item, str):
            snippets.append(item)
            continue
        title = item.get("title", "")
        content = item.get("content", "")
        url = item.get("url", "")
        snippets.append(f"- **{title}**\n  {content[:300]}...\n  Source: {url}")

    # fallback si rien
    if not snippets and isinstance(results, str):
        snippets = [results]
        
    context_md = (
        "## Contexte benchmarks LLM (Tavily)\n\n"
        "Résultats web récents sur les performances de Mistral / Devstral "
        "et autres LLM :\n\n" + "\n\n".join(snippets)
    )

    return {"messages": state["messages"] + [HumanMessage(content=context_md)]}

@traceable(name="generation_node")
def generation_node(state: MessageGraph) -> dict:
    """Devstral génère une version friendly du message utilisateur."""
    user_message = state["messages"][0].content
    context = "\n\n".join(m.content for m in state["messages"][1:])
    improved = generate_chain.invoke({"input": user_message, "context": context})
    return {"messages": [HumanMessage(content=improved)]}

@traceable(name="reflection_node")
def reflection_node(state: MessageGraph) -> dict:
    """Devstral analyse perfs/benchmarks vs autres LLM."""
    user_message = state["messages"][0].content
    context = "\n\n".join(m.content for m in state["messages"][1:])
    reflection = reflect_chain.invoke({"input": user_message, "context": context})
    tagged = f"[FINAL_DEVSTRAL]\n{reflection}"
    return {"messages": [HumanMessage(content=tagged)]}

@traceable(name="validate_devstral_bench_node")
def validate_devstral_bench_node(state: MessageGraph) -> dict:
    """Valide la présence de chiffres + concurrents et ajoute un rapport Markdown."""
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
    return {"messages": state["messages"] + [HumanMessage(content='\n'.join(report_md))]}

@traceable(name="write_markdown_node")
def write_markdown_node(state: MessageGraph) -> dict:
    """
    Construit Devstral.md en combinant :
    - la sortie principale,
    - les benchmarks LLM (si présents),
    - les actus Mistral AI (Tavily).
    """
    final_content = None
    bench_block = None
    mistral_news_block = None

    for msg in state["messages"]:
        if not isinstance(msg, HumanMessage):
            continue

        content = msg.content
        
         # 1) valeur par défaut
        cgu_answer = None

        # Sortie principale (optionnellement taggée)
        if content.startswith("[FINAL_DEVSTRAL]"):
            final_content = content.replace("[FINAL_DEVSTRAL]\n", "", 1)

        # Benchmarks LLM (Playwright / llm-stats)
        if content.startswith("## Benchmarks LLM actuels (llm-stats.com)"):
            bench_block = content

        # Actus Mistral AI (Tavily)
        if content.startswith("## Actus récentes Mistral AI (Tavily)"):
            mistral_news_block = content

        if content.startswith("[MISTRAL_CGU_ANSWER]"):
            cgu_answer = content.replace("[MISTRAL_CGU_ANSWER]\n", "", 1)

    if final_content is None:
        human_msgs = [m for m in state["messages"] if isinstance(m, HumanMessage)]
        if human_msgs:
            final_content = human_msgs[-1].content
        else:
            final_content = "_Aucun contenu principal généré._"

    sections: list[str] = []

    sections.extend([
        "# Devstral 2 – Rapport complet",
        "",
        "_Pipeline LangGraph (Devstral 2 via OpenRouter, Tavily, Playwright, RAG CGU Mistral)._",
        "",
        "## Sortie principale",
        "",
        final_content,
        "## Réponse CGU Mistral",
        "",
        cgu_answer or "_Aucune réponse RAG générée._",
    ])

    extra_sections: list[str] = []
    if bench_block:
        extra_sections.append(bench_block)
    if mistral_news_block:
        extra_sections.append(mistral_news_block)

    if extra_sections:
        sections.append("")
        sections.append("## Benchmarks et actus LLM")
        sections.append("")
        sections.extend(extra_sections)

    sections.append("")
    sections.append("Enjoy 😊")

    markdown_content = "\n".join(sections)

    output_path = os.path.join(os.path.dirname(__file__), "Devstral.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(markdown_content)

    return {"messages": state["messages"]}


@traceable(name="mistral_news_node")
def mistral_news_node(state: MessageGraph) -> dict:
    query = (
        "Dernières actualités Mistral AI et Devstral 2, "
        "annonces de modèles, outils (Vibe Code CLI), benchmarks récents"
    )

    raw = tavily_tool.invoke({"query": query})
    results = raw if isinstance(raw, list) else []

    snippets = []
    for item in results[:3]:
        if isinstance(item, str):
            snippets.append(f"- {item}")
            continue
        if not isinstance(item, dict):
            snippets.append(f"- {str(item)}")
            continue

        title = item.get("title", "")
        content = item.get("content", "") or item.get("snippet", "")
        url = item.get("url", "") or item.get("source", "")
        snippets.append(
            f"- **{title}**\n  {content[:240]}...\n  Source: {url}"
        )

    news_md = (
        "## Actus récentes Mistral AI (Tavily)\n\n"
        + "\n\n".join(snippets)
        if snippets
        else "## Actus récentes Mistral AI (Tavily)\n\n_Aucune actu trouvée._"
    )

    msg = HumanMessage(content=news_md)
    return {"messages": state["messages"] + [msg]}

@traceable(name="current_llm_benchmarks_node")
def current_llm_benchmarks_node(state: MessageGraph) -> dict:
    """
    Scrape llm-stats.com avec Playwright et ajoute un tableau Markdown
    des benchmarks LLM actuels dans l'historique.
    """
    table_md = fetch_llm_stats_table_playwright(max_rows=10)

    content = (
        "## Benchmarks LLM actuels (llm-stats.com)\n\n"
        f"{table_md}\n\n"
        "_Source: https://llm-stats.com/benchmarks/llm-leaderboard-full_"
    )

    msg = HumanMessage(content=content)
    return {"messages": state["messages"] + [msg]}


@traceable(name="mistral_cgu_rag_node")
def mistral_cgu_rag_node(state: MessageGraph) -> dict:
    """
    Utilise la base Chroma 'mistral_cgu' pour répondre à une question
    sur la politique de confidentialité Mistral.
    """
    user_msg = state["messages"][-1]
    question = user_msg.content

    rag_chain = build_rag_chain()
    answer = rag_chain.invoke(question)

    msg = HumanMessage(content="[MISTRAL_CGU_ANSWER]\n" + answer.content)
    return {"messages": state["messages"] + [msg]}



### 
# Self RAG Retriever
###

# --- Self-RAG CGU: PLAN ---

def mistral_cgu_plan_node(state: MessageGraph) -> MessageGraph:
    question = state.get("cgu_question") or ""

    # fallback: dernière question utilisateur si cgu_question est vide
    if not question:
        for msg in reversed(state["messages"]):
            if getattr(msg, "type", None) == "human":
                question = msg.content
                break

    prompt = f"""
Tu es un assistant spécialisé sur la politique de confidentialité de Mistral AI.

Question: {question}

1. Dis si tu as besoin de consulter la base documentaire (PDF CGU Mistral) pour répondre.
2. Si oui, propose une requête de recherche concise (en français) pour interroger la base.

Réponds STRICTEMENT au format:
[RETRIEVE] yes|no
[QUERY] <requête ou vide>
""".strip()

    out = llm.invoke(prompt)
    text = out.content if hasattr(out, "content") else str(out)

    # parsing très simple/robuste
    retrieve = False
    if "[RETRIEVE]" in text:
        frag = text.split("[RETRIEVE]", 1)[1].splitlines()[0].lower()
        retrieve = "yes" in frag

    query = ""
    if "[QUERY]" in text:
        query = text.split("[QUERY]", 1)[1].strip()

    scores = state.get("cgu_self_scores", {})
    scores["retrieve"] = retrieve
    scores["query"] = query or question

    state["cgu_question"] = question
    state["cgu_self_scores"] = scores

    state["messages"] = state["messages"] + [
        AIMessage(content=f"[CGU_PLAN]\n{text}")
    ]
    return state


# --- Self-RAG CGU: RETRIEVE ---

def mistral_cgu_retrieve_node(state: MessageGraph) -> MessageGraph:
    scores = state.get("cgu_self_scores", {})
    if not scores.get("retrieve", False):
        # Pas de retrieval -> contexte vide
        state["cgu_chunks"] = []
        state["cgu_metadata"] = []
        return state

    query = scores.get("query") or state.get("cgu_question") or ""

    retriever = build_retriever()
    docs = retriever.get_relevant_documents(query)

    chunks = [d.page_content for d in docs]
    metas = [d.metadata for d in docs]

    state["cgu_chunks"] = chunks
    state["cgu_metadata"] = metas

    preview = "\n\n---\n\n".join(c[:400] for c in chunks)
    state["messages"] = state["messages"] + [
        AIMessage(content=f"[CGU_RETRIEVE]\nQuery: {query}\n\n{preview}")
    ]
    return state


# --- Self-RAG CGU: ANSWER ---

def mistral_cgu_answer_node(state: MessageGraph) -> MessageGraph:
    question = state.get("cgu_question") or ""
    chunks = state.get("cgu_chunks", [])

    context = "\n\n".join(chunks[:8])

    prompt = f"""
Tu réponds STRICTEMENT à partir de la politique de confidentialité de Mistral AI.

Question: {question}

Contexte (extraits de la politique):
{context}

1. Donne une réponse détaillée en français.
2. Indique si la réponse est entièrement, partiellement, ou non supportée par les extraits.

Format STRICT:
[ANSWER]
<réponse en français>

[SUPPORT] full|partial|none
[REASON] <explication courte>
""".strip()

    out = llm.invoke(prompt)
    text = out.content if hasattr(out, "content") else str(out)

    support = "partial"
    if "[SUPPORT]" in text:
        line = text.split("[SUPPORT]", 1)[1].splitlines()[0].strip().lower()
        if "full" in line:
            support = "full"
        elif "none" in line:
            support = "none"

    scores = state.get("cgu_self_scores", {})
    scores["support"] = support
    scores["raw_answer"] = text
    state["cgu_self_scores"] = scores

    state["messages"] = state["messages"] + [
        AIMessage(content=f"[MISTRAL_CGU_ANSWER]\n{text}")
    ]
    return state


# --- Self-RAG CGU: CRITIQUE ---

def mistral_cgu_critique_node(state: MessageGraph) -> MessageGraph:
    scores = state.get("cgu_self_scores", {})
    answer_block = scores.get("raw_answer", "")
    question = state.get("cgu_question") or ""
    chunks = state.get("cgu_chunks", [])

    passages = "\n\n".join(chunks[:6])

    prompt = f"""
Tu es un critique factuel.

Question: {question}

Passages fournis:
{passages}

Réponse proposée:
{answer_block}

1. Dis si la réponse est bien supportée par les passages.
2. Dis si on doit relancer un retrieval plus ciblé ou reformuler la requête.
3. Propose une nouvelle requête si nécessaire.

Réponds STRICTEMENT au format:
[SUPPORT_OK] yes|no
[RETRIEVE_AGAIN] yes|no
[NEW_QUERY] <requête ou vide>
[COMMENT] <analyse courte>
""".strip()

    out = llm.invoke(prompt)
    text = out.content if hasattr(out, "content") else str(out)

    retrieve_again = False
    if "[RETRIEVE_AGAIN]" in text:
        frag = text.split("[RETRIEVE_AGAIN]", 1)[1].splitlines()[0].lower()
        retrieve_again = "yes" in frag

    new_query = ""
    if "[NEW_QUERY]" in text:
        new_query = text.split("[NEW_QUERY]", 1)[1].splitlines()[0].strip()

    scores["critique"] = text
    scores["retrieve_again"] = retrieve_again
    if new_query:
        scores["query"] = new_query

    state["cgu_self_scores"] = scores

    state["messages"] = state["messages"] + [
        AIMessage(content=f"[CGU_CRITIQUE]\n{text}")
    ]
    return state