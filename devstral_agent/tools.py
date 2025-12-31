from langchain.tools import tool
from langsmith import traceable
import re

@tool("devstral_bench_validator")
@traceable(name="devstral_bench_validator")
def devstral_bench_validator(text: str) -> dict:
    """
    Contrôle qualité d'un texte Devstral 2:
    - présence de chiffres de perfs/benchmarks,
    - mention de modèles concurrents,
    - score global de validité.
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
