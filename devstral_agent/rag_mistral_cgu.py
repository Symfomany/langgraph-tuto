import torch
from sentence_transformers import SentenceTransformer
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough
from langchain_community.document_loaders import  PyPDFLoader
import os
import re
import requests
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from devstral_agent.config import llm


PDF_URL = "https://mistral.ai/static/doc/fr-politique-de-confidentialite.pdf"
BASE_DIR = os.path.dirname(__file__)
PDF_PATH = os.path.join(BASE_DIR, "mistral_cgu.pdf")
TXT_PATH = os.path.join(BASE_DIR, "mistral_cgu_extracted.txt")
CHROMA_DIR = "chroma_mistral_cgu"
COLLECTION_NAME = "mistral_cgu"


## CUDA if GPU detected
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"[RAG] Device embeddings: {device}")

st_model = SentenceTransformer(
    "dangvantuan/french-document-embedding",
    trust_remote_code=True,
    device=device,
)


class STEmbeddings:
    def embed_documents(self, texts):
        return st_model.encode(texts, show_progress_bar=False).tolist()

    def embed_query(self, text):
        return st_model.encode([text], show_progress_bar=False)[0].tolist()

DOCUSIGN_PATTERN = re.compile(r"Docusign Envelope ID[: ]", re.IGNORECASE)

def strip_docusign(text: str) -> str:
    lines = text.splitlines()
    kept = []
    for line in lines:
        if DOCUSIGN_PATTERN.search(line):
            continue
        kept.append(line)
    return "\n".join(kept)

def normalize_french_paragraphs(docs: list[Document]) -> list[Document]:
    clean = []
    for d in docs:
        text = d.page_content

        # 1) supprimer les multiples sauts de ligne excessifs
        #    (on garde les doubles \n\n comme séparateurs de paragraphe)
        lines = [l.strip() for l in text.splitlines()]
        buf = []
        paragraphs = []
        for line in lines:
            if not line:
                # ligne vide = fin de paragraphe
                if buf:
                    paragraph = " ".join(buf).strip()
                    paragraphs.append(paragraph)
                    buf = []
            else:
                buf.append(line)
        if buf:
            paragraph = " ".join(buf).strip()
            paragraphs.append(paragraph)

        new_text = "\n\n".join(paragraphs)
        new_text = re.sub(r"\s+", " ", new_text)
        new_text = re.sub(r"\n\s*\n", "\n\n", new_text)
        clean.append(Document(page_content=new_text, metadata=d.metadata))
    return clean

def ingest_cgu():
    """Télécharge le PDF, extrait le texte propre, dump dans un .txt et remplit Chroma."""
    print("[RAG] Étape 1/4 – Téléchargement du PDF Mistral...")
    resp = requests.get(PDF_URL, timeout=30)
    resp.raise_for_status()

    with open(PDF_PATH, "wb") as f:
        f.write(resp.content)
    print(f"[RAG]   -> PDF sauvegardé dans {PDF_PATH}")

    print("[RAG] Étape 2/4 – Extraction texte du PDF...")
    pdf_loader = PyPDFLoader(PDF_PATH)
    pdf_docs = pdf_loader.load()
    print(f"[RAG]   -> {len(pdf_docs)} pages PDF chargées")

    # Filtrage des pages/bouts très binaires (signatures, ByteRange, etc.)
    clean_docs = []
    for d in pdf_docs:
        txt = d.page_content or ""
        printable = sum(c.isprintable() or c.isspace() for c in txt)
        ratio = printable / max(len(txt), 1)
        if ratio < 0.7:
            continue
        if "ByteRange[" in txt or "Certificate Of Completion" in txt:
            continue
        
        # suppression des lignes DocuSign
        txt = strip_docusign(txt)

        clean_docs.append(Document(page_content=txt, metadata=d.metadata))

    clean_docs = normalize_french_paragraphs(clean_docs)
    print(f"[RAG]   -> {len(clean_docs)} pages après normalisation")

    full_text = "\n\n".join(d.page_content for d in clean_docs)
    with open(TXT_PATH, "w", encoding="utf-8") as f:
        f.write(full_text)

    print(f"[RAG]   -> Texte extrait sauvegardé dans {TXT_PATH}")

    print("[RAG] Étape 3/4 – Découpage en chunks (paragraphes FR + overlap)...")

    # 1) splitter “paragraphe” orienté français
    paragraph_splitter = RecursiveCharacterTextSplitter(
         # priorité aux paragraphes, puis phrases, puis mots
        separators=["\n\n", "\n", ". ", " ", ""],
        chunk_size=1200,
        chunk_overlap=200,
    )
    splits = paragraph_splitter.split_documents(clean_docs)

    CHUNKS_TXT_PATH = os.path.join(BASE_DIR, "mistral_cgu_chunks_debug.txt")
    with open(CHUNKS_TXT_PATH, "w", encoding="utf-8") as f:
        for i, d in enumerate(splits):
            f.write(f"----- CHUNK {i} -----\n")
            f.write(d.page_content)
            f.write("\n\n")

    print(f"[RAG]   -> {len(splits)} chunks générés")

    print("[RAG] Étape 4/4 – Vectorisation + stockage Chroma...")
    embeddings = STEmbeddings()
    vectordb = Chroma.from_documents(
        documents=splits,
        embedding=embeddings,
        collection_name=COLLECTION_NAME,
        persist_directory=CHROMA_DIR,
    )
    vectordb.persist()
    print(f"[RAG]   -> Base Chroma persistée dans '{CHROMA_DIR}'")
    print("[RAG] Ingestion terminée ✅") 
def build_retriever():
    embeddings = STEmbeddings()
    vectordb = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )
    return vectordb.as_retriever(
        search_type="mmr",
        search_kwargs={"k": 8},
    )


def build_rag_chain():
    retriever = build_retriever()

    prompt = ChatPromptTemplate.from_template(
        """Tu es un assistant juridique qui répond STRICTEMENT
à partir de la politique de confidentialité de Mistral AI (PDF).

Si l'information n'est pas dans ce document, dis clairement que ce n'est pas précisé.

Question utilisateur :
{question}

Contexte (extraits de la politique) :
{context}

Réponse détaillée en français, structurée et fidèle au texte."""
    )

    def format_docs(docs):
        return "\n\n".join(d.page_content for d in docs)

    return (
        RunnableParallel(
            context=retriever | format_docs,
            question=RunnablePassthrough(),
        )
        | prompt
        | llm
    )


def main():
    print("[RAG] Test RAG CGU Mistral – spécial questions email")

    # Optionnel : re-ingestion
    ingest_cgu()

    question = "Combien de temps conservons-nous vos données personnelles ?"


    print("\n[TEST] === RETRIEVAL SEUL ===")
    retriever = build_retriever()
    docs = retriever.invoke(question)
    print(f"[TEST] {len(docs)} documents récupérés :\n")




    # for i, d in enumerate(docs, start=1):
    #     print(f"----- Document {i} -----")
    #     print(d.page_content[:600])
    #     print("\n")

    print("\n[TEST] === CHAÎNE RAG COMPLÈTE ===")
    rag_chain = build_rag_chain()
    answer = rag_chain.invoke(question)

    print("\n[TEST] Réponse RAG :\n")
    print(answer.content)


if __name__ == "__main__":
    main()
