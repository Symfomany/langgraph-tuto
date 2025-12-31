

Voici un exemple de `README.md` en français pour documenter ton graphe et ton pattern.

Voici le graph Analyse:

https://smith.langchain.com/o/b21efad8-428c-4881-9841-1be7c287b950/projects/p/0fa00bb9-ca70-4288-8fc2-f9c8775344f8?peeked_trace=b5edf6c4-72e4-4f1b-a3aa-299053833a96&peek=b5edf6c4-72e4-4f1b-a3aa-299053833a96&timeModel=%7B%22duration%22%3A%227d%22%7D


# Architecture

devstral_agent/
  __init__.py
  config.py          # chargement .env, création LLM + Tavily
  schema.py          # MessageGraph, constantes de nœuds
  prompts.py         # prompts + chains (generate / reflect)
  tools.py           # tool devstral_bench_validator
  nodes.py           # benchmarks_node / generation_node / reflection_node / validate_node / write_md_node
  graph_builder.py   # construction du StateGraph + run_graph
main.py              # point d’entrée CLI



***

# LangGraph Message Processor avec OpenRouter (Devstral 2)

Ce projet illustre un **graphe de traitement de messages** construit avec LangGraph et un LLM Mistral Devstral 2 exposé via l’API OpenRouter.  
L’objectif est de prendre un message utilisateur, l’améliorer, puis le faire passer dans une boucle de réflexion pour obtenir une version plus percutante et enrichie.

## Architecture du graphe

Le graphe repose sur un schéma d’état simple, `MessageGraph`, qui ne contient qu’une seule clé : `messages`, une liste d’objets `BaseMessage` gérée par le helper `add_messages` de LangGraph.  
Deux nœuds principaux composent le flux :

- **GENERATE** : améliore le message courant (style plus sympathique et friendly avec smileys).  
- **REFLECT** : analyse le message et propose des suggestions d’amélioration plus informatives.

Le graphe est initialisé avec `GENERATE` comme point d’entrée, puis alterne entre **GENERATE** et **REFLECT** jusqu’à ce que la condition d’arrêt soit atteinte (plus de 6 messages dans l’historique), auquel cas le graphe renvoie `END`.

## Pattern utilisé : Generate–Reflect Loop

Le pattern implémenté est un **cycle Génération → Réflexion** :

1. **Génération (`generation_node`)**  
   - Récupère le dernier message de l’état.  
   - Appelle `generate_chain` (prompt d’amélioration + LLM Devstral 2 + parser texte).  
   - Ajoute la réponse comme un nouveau `HumanMessage` dans la liste `messages`.

2. **Réflexion (`reflection_node`)**  
   - Récupère le dernier message (celui généré ou amélioré).  
   - Appelle `reflect_chain` (prompt d’analyse + LLM Devstral 2 + parser texte).  
   - Ajoute la réponse comme un nouveau `HumanMessage`.

3. **Condition de continuation**  
   - La fonction `should_continue` vérifie la longueur de `messages`.  
   - Si plus de 6 messages, le graphe renvoie `END`, sinon il retourne vers le nœud **REFLECT**, créant une boucle GENERATE ↔ REFLECT.

Ce pattern permet de chaîner plusieurs passes d’amélioration / analyse, en s’appuyant sur l’historique de la conversation stocké dans l’état du graphe.

## Intégration OpenRouter / Devstral 2

Le projet ne dépend pas de l’API OpenAI : il utilise **OpenRouter** comme passerelle vers le modèle **`mistralai/devstral-2512:free`**.

Configuration (dans le code) :

- `OPENROUTER_API_KEY` : clé API OpenRouter.  
- `OPENROUTER_BASE_URL` : `https://openrouter.ai/api/v1`.  
- `ChatOpenAI` est instancié avec :
  - `model="mistralai/devstral-2512:free"`  
  - `api_key=OPENROUTER_API_KEY`  
  - `base_url=OPENROUTER_BASE_URL`  
  - `temperature=0.7`, `max_tokens=1024`  
  - `default_headers` pour fournir `HTTP-Referer` et `X-Title` (recommandé par OpenRouter pour l’analytics et la politique d’usage).

Les prompts sont définis via `ChatPromptTemplate` :

- `generate_prompt` : améliore un message pour le rendre plus sympathique et friendly avec smileys.  
- `reflect_prompt` : propose des suggestions d’amélioration plus percutantes et informatives.

Les deux prompts sont chaînés avec le LLM et `StrOutputParser` pour obtenir un texte brut.

## Exécution du projet

### Prérequis

- Python 3.9+  
- Environnement virtuel + gestionnaire de dépendances (Poetry ou équivalent)  
- Clé API OpenRouter valide

### Installation (avec Poetry)

```bash
poetry install
```

Assure-toi que `langgraph`, `langchain-core`, `langchain-openai`, `python-dotenv` et leurs dépendances sont présents dans ton fichier de configuration.

### Configuration

Dans un fichier `.env` à la racine du projet, configure ta clé OpenRouter :

```env
OPENROUTER_API_KEY=sk-or-xxxx...
```

Adapte ensuite le code pour lire la clé à partir de l’environnement (remplacer la valeur en dur).

### Lancer le graphe

Depuis la racine du projet :

```bash
poetry run python main.py
```

Le script :

- Affiche la représentation Mermaid et ASCII du graphe.  
- Construit un message de test demandant une liste à puces sur les nouveautés de Mistral AI.  
- Invoque `graph.invoke(inputs)` avec ce message.  
- Affiche la réponse finale générée par le nœud de sortie.

## Points clés à retenir

- **LangGraph** gère l’orchestration des nœuds (état, transitions, condition d’arrêt).  
- **OpenRouter + Devstral 2** fournit la puissance du LLM sans dépendre directement de l’API OpenAI.  
- Le pattern **Generate–Reflect** permet de combiner amélioration stylistique et analyse critique en plusieurs passes.  
- Le graphe est facilement extensible : il suffit d’ajouter de nouveaux nœuds (ex. validation, classification, filtrage) et de modifier les transitions pour enrichir le pipeline de traitement.

[1](https://ppl-ai-file-upload.s3.amazonaws.com/web/direct-files/attachments/images/37014263/d3be7425-14e4-4e3c-98c2-ef09b2951a48/image.jpg)