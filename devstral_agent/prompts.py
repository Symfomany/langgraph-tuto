from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from .config import llm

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
