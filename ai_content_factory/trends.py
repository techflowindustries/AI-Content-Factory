import math
import re
from datetime import datetime, timezone

FINANCE_TERMS = {
    "economia", "inflação", "juros", "selic", "banco central", "dólar",
    "real", "bolsa", "ibovespa", "ações", "investimento", "investimentos",
    "bitcoin", "criptomoeda", "cripto", "mercado financeiro", "finanças",
    "dinheiro", "renda", "salário", "emprego", "desemprego", "imposto",
    "tributação", "dívida", "crédito", "bancos", "empresa", "empresas",
    "negócios", "lucro", "prejuízo", "fusão", "aquisição", "petróleo",
    "ouro", "commodities", "nasdaq", "wall street", "fed", "federal reserve",
    "tarifa", "tarifas", "comércio", "recessão", "gdp", "pib", "ia", "inteligência artificial"
}

def _text(item):
    return f"{item.get('title', '')} {item.get('summary', '')}".lower()

def _finance_relevance(item):
    text = _text(item)
    hits = sum(1 for term in FINANCE_TERMS if term in text)
    return min(hits / 4, 1.0)

def _freshness(item):
    raw = item.get("published")
    if not raw:
        return 0.35
    try:
        published = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        age_hours = max(0, (datetime.now(timezone.utc) - published).total_seconds() / 3600)
        return max(0.0, 1.0 - age_hours / 72)
    except (TypeError, ValueError):
        return 0.35

def _traffic(item):
    return min(math.log10(max(1, int(item.get("traffic", 0))) + 1) / 7, 1.0)

def _tokens(title):
    return set(re.findall(r"[a-zà-ÿ0-9]{3,}", title.lower()))

def rank_finance_topics(items, limit=20):
    """Rank finance/economics stories using relevance, freshness and trend traffic."""
    ranked = []
    for item in items:
        relevance = _finance_relevance(item)
        if relevance == 0:
            continue
        freshness = _freshness(item)
        traffic = _traffic(item)
        score = 0.50 * relevance + 0.30 * freshness + 0.20 * traffic
        ranked.append({
            **item,
            "trend_score": round(score * 100, 2),
            "score_breakdown": {
                "finance_relevance": round(relevance, 3),
                "freshness": round(freshness, 3),
                "trend_traffic": round(traffic, 3),
            },
        })

    ranked.sort(key=lambda x: (x["trend_score"], x.get("published", "")), reverse=True)

    # Remove near-duplicate headlines while retaining stories from different outlets.
    selected = []
    seen_tokens = []
    for item in ranked:
        tokens = _tokens(item.get("title", ""))
        duplicate = any(
            len(tokens & previous) / max(1, len(tokens | previous)) >= 0.58
            for previous in seen_tokens
        )
        if duplicate:
            continue
        selected.append(item)
        seen_tokens.append(tokens)
        if len(selected) >= limit:
            break
    return selected
