import json, os, sys
from pathlib import Path
from dotenv import load_dotenv
from ai_content_factory.research import collect_items
from ai_content_factory.trends import rank_finance_topics
from ai_content_factory.writer import create_scripts
from ai_content_factory.render import make_video

ROOT = Path(__file__).resolve().parent

def main():
    load_dotenv(ROOT / ".env")
    settings = json.loads((ROOT / "config/settings.json").read_text(encoding="utf-8"))
    data_dir = Path(os.getenv("DATA_DIR", ROOT / "data"))
    output_dir = Path(os.getenv("OUTPUT_DIR", ROOT / "output"))
    data_dir.mkdir(exist_ok=True)
    output_dir.mkdir(exist_ok=True)

    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("Configure o secret GROQ_API_KEY em Settings > Secrets and variables > Actions.")

    raw_items = collect_items(settings["sources"])
    if not raw_items:
        raise RuntimeError("Não foi possível coletar pautas dos feeds RSS.")

    ranked_items = rank_finance_topics(
        raw_items,
        limit=int(settings.get("trend_scoring", {}).get("max_candidates", 20))
    )
    if not ranked_items:
        raise RuntimeError("Nenhuma pauta de economia/finanças passou pelo filtro de relevância.")

    (data_dir / "research.json").write_text(
        json.dumps(raw_items, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (data_dir / "ranked_topics.json").write_text(
        json.dumps(ranked_items, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    count = int(os.getenv("VIDEOS_PER_RUN", settings["channel"].get("videos_per_run", 1)))
    scripts = create_scripts(ranked_items, count=count)
    manifest = []
    for index, video in enumerate(scripts, start=1):
        path = make_video(video, output_dir, index)
        manifest.append({**video, "video_path": str(path)})

    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Concluído: {len(manifest)} vídeo(s) gerado(s).")
    print("Melhor pauta:", ranked_items[0]["title"])
    print("Pontuação:", ranked_items[0]["trend_score"])
    for item in manifest:
        print(item["video_path"])

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        raise
