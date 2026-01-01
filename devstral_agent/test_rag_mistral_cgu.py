# devstral_agent/test_rag_mistral_cgu.py
import torch
from devstral_agent.rag_mistral_cgu import (
    ingest_cgu,
    build_retriever,
    build_rag_chain,
)


def main():
    print("[TEST] Device torch:", torch.cuda.is_available(), torch.cuda.device_count())

    # Optionnel: relancer une ingestion
    # print("[TEST] Re-ingestion CGU Mistral...")
    # ingest_cgu()

    print("\n[TEST] === RETRIEVAL SEUL ===")
    retriever = build_retriever()

    question = "Quels sont mes droits mentionnés ?"
    print(f"[TEST] Question : {question}\n")

    docs = retriever.invoke(question)
    print(f"[TEST] {len(docs)} documents récupérés :\n")

    print("\n[TEST] === CHAÎNE RAG COMPLÈTE ===")
    rag_chain = build_rag_chain()
    answer = rag_chain.invoke(question)

    print("\n[TEST] Réponse RAG :\n")
    print(answer.content)


if __name__ == "__main__":
    main()
