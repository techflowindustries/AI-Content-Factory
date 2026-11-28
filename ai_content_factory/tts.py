import asyncio
from pathlib import Path

import edge_tts

# Try the preferred documentary voice first, then known Brazilian Portuguese
# neural voices if Edge's service does not return audio.
VOICES = (
    ("pt-BR-DonatoNeural", "-5%", "-2Hz"),
    ("pt-BR-AntonioNeural", "-5%", "-2Hz"),
    ("pt-BR-FranciscaNeural", "-5%", "-2Hz"),
)


async def _generate_audio(text, output_path, voice, rate, pitch):
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume="+0%",
        pitch=pitch,
    )
    await communicate.save(str(output_path))


async def _generate_with_fallback(text, output_path):
    errors = []

    for voice, rate, pitch in VOICES:
        for attempt in range(1, 3):
            try:
                output_path.unlink(missing_ok=True)
                print(
                    f"Gerando narração com {voice} "
                    f"(tentativa {attempt}/2)..."
                )
                await _generate_audio(text, output_path, voice, rate, pitch)

                if output_path.exists() and output_path.stat().st_size > 1024:
                    print(f"Áudio gerado com sucesso usando {voice}.")
                    return

                raise RuntimeError("O serviço retornou um arquivo de áudio vazio.")

            except Exception as exc:
                errors.append(f"{voice}, tentativa {attempt}: {type(exc).__name__}: {exc}")
                output_path.unlink(missing_ok=True)
                print(f"Falha no TTS: {errors[-1]}")
                if attempt == 1:
                    await asyncio.sleep(2)

    details = "\\n".join(errors[-6:])
    raise RuntimeError(
        "Não foi possível gerar a narração com nenhuma voz do Edge TTS. "
        "Últimos erros:\\n" + details
    )


def generate_audio(text, output_path):
    if not text or not text.strip():
        raise RuntimeError("O texto da narração está vazio.")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    asyncio.run(_generate_with_fallback(text.strip(), output_path))

    if not output_path.exists() or output_path.stat().st_size <= 1024:
        raise RuntimeError("O Edge TTS não gerou um arquivo de áudio válido.")

    return str(output_path)
