import torch
from sentence_transformers import SentenceTransformer
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough
from langchain_community.document_loaders import WebBaseLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import llm

PDF_URL = "https://mistral.ai/static/doc/fr-politique-de-confidentialite.pdf"
CHROMA_DIR = "chroma_mistral_cgu"
COLLECTION_NAME = "mistral_cgu"

device = "cuda" if torch.cuda.is_available() else "cpu"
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

def ingest_cgu():
    loader = WebBaseLoader(PDF_URL)
    docs = loader.load()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000, chunk_overlap=200,
        separators=["\n\n", "\n", ".", " ", ""],
    )
    splits = splitter.split_documents(docs)

    embeddings = STEmbeddings()
    vectordb = Chroma.from_documents(
        documents=splits,
        embedding=embeddings,
        collection_name=COLLECTION_NAME,
        persist_directory=CHROMA_DIR,
    )
    vectordb.persist()

def build_retriever():
    embeddings = STEmbeddings()
    vectordb = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )
    return vectordb.as_retriever(search_type="mmr", search_kwargs={"k": 4})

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
