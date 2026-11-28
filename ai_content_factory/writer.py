import json
from .gemini import generate_json


def create_scripts(items, count=1):
    if not items:
        raise RuntimeError("Nenhuma pauta relevante de economia/finanças foi encontrada.")

    videos = []
    for item in items[:max(count * 3, count)]:
        if len(videos) >= count:
            break

        prompt = f"""
Você é roteirista e editor de um canal documental brasileiro sobre dinheiro,
economia, negócios e investimentos.

Crie UM roteiro original para um YouTube Short vertical de aproximadamente
40 a 60 segundos. O vídeo deve ter ritmo de documentário moderno, com gancho
forte, explicação clara e conclusão memorável. Público geral interessado em
economia e negócios.

REGRAS:
- Use somente fatos sustentados pela pauta fornecida.
- Não invente números, datas, falas, citações ou relações causais.
- Diferencie fatos confirmados de interpretações.
- Não dê recomendação personalizada de investimento.
- Evite clickbait enganoso e promessas de enriquecimento.
- Narração natural em português brasileiro.
- Sugira imagens de apoio licenciadas, cenas de empresas/mercados, gráficos,
  documentos públicos e motion graphics. Não sugira copiar vídeos de outros canais.
- Não use personagens cartoon nem estética infantil.

Retorne APENAS JSON neste formato:
{{
  "videos": [
    {{
      "title": "título curto e específico",
      "hook": "gancho inicial",
      "narration": "narração completa",
      "caption": "descrição para publicação",
      "hashtags": ["#economia", "#negocios"],
      "sources": [
        {{"title": "título da fonte", "url": "URL"}}
      ],
      "visuals": [
        "cena 1 com B-roll ou gráfico sugerido",
        "cena 2 com B-roll ou gráfico sugerido"
      ]
    }}
  ]
}}

PAUTA RANQUEADA:
{json.dumps(item, ensure_ascii=False)}
"""
        result = generate_json(prompt)
        generated = result.get("videos", [])
        if generated:
            generated[0]["trend_score"] = item.get("trend_score")
            generated[0]["trend_source"] = item.get("url")
            videos.append(generated[0])

    if not videos:
        raise RuntimeError("A IA não retornou roteiros válidos.")
    return videos
