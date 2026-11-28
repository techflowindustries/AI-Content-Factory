import asyncio
from pathlib import Path

import edge_tts

VOICES = (
    ("pt-BR-DonatoNeural", "-5%", "-2Hz"),
    ("pt-BR-AntonioNeural", "-5%", "-2Hz"),
    ("pt-BR-FranciscaNeural", "-5%", "-2Hz"),
)


async def _stream_audio(text, output_path, voice, rate, pitch):
    communicate = edge_tts.Communicate(
        text=text, voice=voice, rate=rate, volume="+0%", pitch=pitch
    )
    boundaries = []
    audio_bytes = 0
    with output_path.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                data = chunk.get("data", b"")
                audio_file.write(data)
                audio_bytes += len(data)
            elif chunk["type"] == "WordBoundary":
                data = chunk.get("data", {})
                boundaries.append({
                    "text": data.get("text", ""),
                    "start": data.get("offset", 0) / 10_000_000,
                    "duration": data.get("duration", 0) / 10_000_000,
                })
    if audio_bytes <= 1024:
        raise RuntimeError("O serviço retornou um arquivo de áudio vazio.")
    return boundaries


async def _generate_with_fallback(text, output_path):
    errors = []
    for voice, rate, pitch in VOICES:
        for attempt in range(1, 3):
            try:
                output_path.unlink(missing_ok=True)
                print(f"Gerando narração com {voice} (tentativa {attempt}/2)...")
                boundaries = await _stream_audio(text, output_path, voice, rate, pitch)
                print(f"Áudio gerado com {voice}; {len(boundaries)} marcações de palavras.")
                return boundaries
            except Exception as exc:
                errors.append(f"{voice}, tentativa {attempt}: {type(exc).__name__}: {exc}")
                output_path.unlink(missing_ok=True)
                print(f"Falha no TTS: {errors[-1]}")
                if attempt == 1:
                    await asyncio.sleep(2)
    raise RuntimeError(
        "Não foi possível gerar a narração com nenhuma voz do Edge TTS. "
        "Últimos erros: " + " | ".join(errors[-6:])
    )


def generate_audio(text, output_path):
    if not text or not text.strip():
        raise RuntimeError("O texto da narração está vazio.")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    boundaries = asyncio.run(_generate_with_fallback(text.strip(), output_path))
    if not output_path.exists() or output_path.stat().st_size <= 1024:
        raise RuntimeError("O Edge TTS não gerou um arquivo de áudio válido.")
    return boundaries
