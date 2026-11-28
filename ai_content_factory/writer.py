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
Você é roteirista de um canal documental brasileiro sobre economia, dinheiro e negócios,
com linguagem e ritmo de documentário premium para YouTube.

Crie UM roteiro original para um YouTube Short vertical de 40 a 60 segundos.

REGRAS DE NARRAÇÃO:
- Escreva em português brasileiro natural, como uma pessoa explicando uma história.
- O texto deve soar bem em voz alta: frases curtas, pausas naturais e transições claras.
- Evite frases excessivamente formais, listas, jargões desnecessários e construções típicas de texto de IA.
- Use aproximadamente 100 a 125 palavras. Não escreva instruções de edição dentro da narração.
- Abra com um gancho específico, explique o contexto e termine com uma conclusão memorável.
- Use somente fatos sustentados pela pauta. Não invente números, datas, falas ou relações causais.
- Diferencie fatos confirmados de interpretações. Não dê recomendação personalizada de investimento.

REGRAS VISUAIS:
- Sugira de 6 a 8 cenas, em sequência narrativa.
- Cada item de "visuals" deve ser APENAS uma busca visual curta, de 2 a 5 palavras.
- Exemplos válidos: "fábrica de semicondutores", "bolsa de valores", "laboratório universitário", "gráfico de investimentos".
- NÃO escreva "Cena 1:", frases completas, instruções de animação ou explicações.
- Priorize fotografias reais de empresas, fábricas, cidades, laboratórios, pessoas trabalhando,
  dinheiro, documentos e mercados. Não use personagens cartoon nem avatares.

Retorne APENAS JSON neste formato:
{{
  "videos": [
    {{
      "title": "título curto e específico",
      "hook": "gancho inicial",
      "narration": "narração completa",
      "caption": "descrição para publicação",
      "hashtags": ["#economia", "#negocios"],
      "sources": [{{"title": "título da fonte", "url": "URL"}}],
      "visuals": [
        "fábrica de semicondutores",
        "laboratório universitário",
        "bolsa de valores"
      ]
    }}
  ]
}}

PAUTA:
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
