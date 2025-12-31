from playwright.sync_api import sync_playwright

LLM_STATS_URL = "https://llm-stats.com/benchmarks/llm-leaderboard-full"


def fetch_llm_stats_table_playwright(max_rows: int = 15) -> str:
    """
    Utilise Playwright pour charger la page dynamique LLM-Stats
    et retourne un tableau Markdown des premières lignes.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(LLM_STATS_URL, wait_until="networkidle")

        # Attendre que la table principale soit rendue (adaptable selon le sel.)
        page.wait_for_timeout(200)

        # Récupérer tout le HTML de la table (par ex. le premier <table>)
        table_locator = page.locator("table").first
        html = table_locator.inner_html()

        browser.close()

    # Parsing simple à la main pour rester light (tu peux utiliser bs4 si tu préfères)
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(f"<table>{html}</table>", "html.parser")
    table = soup.find("table")
    if table is None:
        return "_Impossible de trouver la table de benchmarks sur llm-stats._"

    headers = [th.get_text(strip=True) for th in table.find_all("th")]
    rows_md = []

    for i, tr in enumerate(table.find_all("tr")[1:]):  # skip header
        if i >= max_rows:
            break
        cells = [td.get_text(strip=True) for td in tr.find_all("td")]
        if not cells:
            continue
        cells = cells[: len(headers)]
        rows_md.append("| " + " | ".join(cells) + " |")

    if not headers or not rows_md:
        return "_Aucune donnée exploitable trouvée sur llm-stats._"

    header_md = "| " + " | ".join(headers) + " |"
    sep_md = "| " + " | ".join(["---"] * len(headers)) + " |"
    md = "\n".join([header_md, sep_md] + rows_md)

    return md
