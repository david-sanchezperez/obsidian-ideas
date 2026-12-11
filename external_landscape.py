"""Comprobador de 'esto ya existe': antes de invertir tiempo en una idea
nueva, busca si ya hay algo parecido fuera (GitHub, Hacker News) y da un
veredicto corto sobre qué hueco real queda, si alguno.

Nace de una sesión (11/12/2026) en la que varias ideas que parecían huecos
sin cubrir ("escanear HF por hardware", "verificador de bulos") resultaron
tener ya herramientas reales existentes (whichllm, llmfit, Loki/Veracity) —
esto existe para que ese chequeo se haga ANTES de construir, no después.
"""
import os
import re

import httpx

LITELLM_URL = os.environ.get("LITELLM_URL", "http://192.168.1.32:4000/v1/chat/completions")
LITELLM_API_KEY = os.environ.get("LITELLM_API_KEY", "sk-litellm-local")

VERDICT_PROMPT = """Te doy una idea de proyecto y resultados reales de búsqueda (GitHub, \
Hacker News) sobre si ya existe algo parecido. Responde en castellano, en 3-5 frases máximo:

1. ¿Ya existe algo que cubra esto de forma directa? Cita el nombre concreto si lo hay en los \
resultados — nunca inventes un nombre que no esté en los resultados.
2. Si existe algo parecido, ¿qué diferenciación real (no cosmética) podría tener esta idea \
frente a ello? Si no ves ninguna diferenciación real, dilo explícitamente en vez de forzar una.
3. Si los resultados no muestran nada parecido, dilo así de claro: "no encontré nada directamente \
parecido" — no es lo mismo que "no existe", solo que esta búsqueda no lo encontró.

Idea:
{idea}

Resultados de búsqueda:
{results}
"""


def search_github_repos(query: str, max_results: int = 5) -> list[dict]:
    resp = httpx.get(
        "https://api.github.com/search/repositories",
        params={"q": query, "sort": "stars", "order": "desc", "per_page": max_results},
        headers={"Accept": "application/vnd.github+json"},
        timeout=15,
    )
    resp.raise_for_status()
    return [
        {
            "name": it["full_name"],
            "stars": it["stargazers_count"],
            "description": it.get("description") or "",
            "url": it["html_url"],
        }
        for it in resp.json().get("items", [])
    ]


def search_hn(query: str, max_results: int = 5) -> list[dict]:
    resp = httpx.get(
        "https://hn.algolia.com/api/v1/search",
        params={"query": query, "tags": "story", "hitsPerPage": max_results},
        timeout=15,
    )
    resp.raise_for_status()
    return [
        {
            "title": h["title"],
            "points": h.get("points", 0),
            "url": h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
        }
        for h in resp.json().get("hits", [])
        if h.get("title")
    ]


def format_results(github: list[dict], hn: list[dict]) -> str:
    lines = []
    if github:
        lines.append("GitHub (por estrellas):")
        for r in github:
            lines.append(f"- {r['name']} ({r['stars']}⭐): {r['description']} — {r['url']}")
    else:
        lines.append("GitHub: sin resultados.")
    if hn:
        lines.append("\nHacker News:")
        for h in hn:
            lines.append(f"- {h['title']} ({h['points']} pts) — {h['url']}")
    else:
        lines.append("\nHacker News: sin resultados.")
    return "\n".join(lines)


def _clean_query(idea_title: str) -> str:
    # Quita puntuación sobrante, se queda con pocas palabras clave — una
    # query de buscador, no una frase completa.
    words = re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ0-9+-]+", idea_title)
    return " ".join(words[:6])


def landscape_report(idea_title: str, idea_summary: str = "") -> dict:
    query = _clean_query(idea_title)
    github = search_github_repos(query)
    hn = search_hn(query)
    results_text = format_results(github, hn)

    resp = httpx.post(
        LITELLM_URL,
        headers={"Authorization": f"Bearer {LITELLM_API_KEY}"},
        json={
            "model": "deepseek-v4-flash",
            "messages": [{
                "role": "user",
                "content": VERDICT_PROMPT.format(
                    idea=f"{idea_title}\n{idea_summary}".strip(),
                    results=results_text,
                ),
            }],
        },
        timeout=90,
    )
    resp.raise_for_status()
    verdict = resp.json()["choices"][0]["message"]["content"]

    return {"query": query, "github": github, "hn": hn, "verdict": verdict}


if __name__ == "__main__":
    import sys
    title = " ".join(sys.argv[1:]) or "idea de prueba"
    report = landscape_report(title)
    print(format_results(report["github"], report["hn"]))
    print("\n--- Veredicto ---")
    print(report["verdict"])
