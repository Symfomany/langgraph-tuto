# Documentation du Graphe de Workflow

## Introduction

Ce document décrit l'architecture et le workflow du graphe de traitement des messages implémenté dans le projet. Le graphe utilise `langgraph` pour orchestrer un pipeline de traitement de messages avec plusieurs étapes clés.

## Architecture du Graphe

### Nœuds du Graphe

Le graphe est composé des nœuds suivants :

1. **BENCH** : Point d'entrée initial pour les benchmarks
2. **CURRENT_BENCH** : Nœud pour les benchmarks actuels des LLM
3. **GENERATE** : Génération de contenu
4. **REFLECT** : Réflexion sur le contenu généré
5. **VALIDATE** : Validation du contenu
6. **MISTRAL_CGU_RAG** : Traitement spécifique Mistral CGU RAG
7. **MISTRAL_NEWS** : Traitement des actualités Mistral
8. **WRITE_MD** : Écriture du résultat final en Markdown

### Flux de Traitement

```mermaid
graph TD
    BENCH --> GENERATE
    GENERATE -->|messages ≤ 3| REFLECT
    REFLECT --> GENERATE
    GENERATE -->|messages > 3| VALIDATE
    VALIDATE --> MISTRAL_CGU_RAG
    MISTRAL_CGU_RAG --> CURRENT_BENCH
    CURRENT_BENCH --> MISTRAL_NEWS
    MISTRAL_NEWS --> WRITE_MD
    WRITE_MD --> END
```

### Logique de Routage

Le graphe implémente une logique conditionnelle après le nœud `GENERATE` :

- Si le nombre de messages est ≤ 3 : boucle vers `REFLECT`
- Si le nombre de messages est > 3 : passe à `VALIDATE`

## Implémentation Technique

### Structure du Code

```python
def build_graph():
    builder = StateGraph(state_schema=MessageGraph)
    # Ajout des nœuds
    builder.add_node(BENCH, benchmarks_node)
    builder.add_node(CURRENT_BENCH, current_llm_benchmarks_node)
    # ... autres nœuds

    # Configuration des transitions
    builder.set_entry_point(BENCH)
    builder.add_edge(BENCH, GENERATE)
    builder.add_conditional_edges(
        GENERATE,
        should_continue,
        {REFLECT: REFLECT, VALIDATE: VALIDATE},
    )
    # ... autres transitions

    return builder.compile()
```

### Fonction de Décision

La fonction `should_continue` détermine le chemin à suivre après la génération :

```python
def should_continue(state: MessageGraph) -> str:
    """
    Routage après GENERATE.

    - Tant que len(messages) <= 3 : on va sur REFLECT (boucle GENERATE <-> REFLECT).
    - Au-delà : on va sur VALIDATE, puis WRITE_MD puis END.
    """
    if len(state["messages"]) > 3:
        return VALIDATE
    return REFLECT
```

## Utilisation

### Exécution du Graphe

Le graphe est exécuté via la fonction `run_graph` :

```python
@traceable(name="run_graph")
def run_graph(initial_content: str) -> dict:
    """Point d'entrée traceable pour exécuter le graphe avec un message initial."""
    from langchain_core.messages import HumanMessage

    inputs = {"messages": [HumanMessage(content=initial_content)]}
    return graph.invoke(inputs)
```

### Exemple d'Utilisation

```python
resultat = run_graph("Contenu initial pour traitement")
print(resultat)
```

## Bonnes Pratiques

1. **Traçabilité** : Tous les appels au graphe sont traçables via le décorateur `@traceable`
2. **Modularité** : Chaque nœud est implémenté séparément pour une meilleure maintenabilité
3. **Clarté** : La logique de routage est explicitement documentée dans le code

## Évolution Possible

- Ajout de nouveaux nœuds pour des traitements spécifiques
- Optimisation des conditions de routage
- Intégration de mécanismes de récupération d'erreurs
