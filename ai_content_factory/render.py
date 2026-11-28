import json
import os
import re
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from .media import find_scene_images
from .tts import generate_audio

W, H = 1080, 1920
BG = (9, 12, 19)
WHITE = (246, 247, 249)
ACCENT = (225, 170, 72)
MUTED = (190, 194, 201)


def _font(bold=True, size=48):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _wrap_pixels(draw, text, font, max_width):
    words = str(text).split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _visual_label(visual):
    value = re.sub(r"^(cena|scene)\s*\d+\s*[:.-]?\s*", "", str(visual), flags=re.I)
    value = re.sub(r"\([^)]*\)", "", value)
    value = re.sub(r"\b(imagens? de|mostrando|ilustrando|gráfico animado de|motion graphics de)\b", "", value, flags=re.I)
    value = re.sub(r"\s+", " ", value).strip(" ,.-")
    return value[:58] or "ECONOMIA E NEGÓCIOS"


def _fallback_graphic(canvas, index):
    """Create a designed editorial background when no reusable photo is found."""
    draw = ImageDraw.Draw(canvas, "RGB")
    # Fine grid and abstract financial chart: never leave an empty black frame.
    for x in range(80, W, 100):
        draw.line((x, 250, x, 1500), fill=(22, 29, 40), width=1)
    for y in range(300, 1500, 100):
        draw.line((60, y, W - 60, y), fill=(22, 29, 40), width=1)
    points = []
    for i in range(9):
        x = 90 + i * 112
        y = 1120 - ((i * 97 + index * 83) % 440)
        points.append((x, y))
    if len(points) > 1:
        draw.line(points, fill=ACCENT, width=8, joint="curve")
        for x, y in points:
            draw.ellipse((x - 10, y - 10, x + 10, y + 10), fill=ACCENT)
    # Low-contrast oversized numeral as a visual anchor.
    draw.text((690, 410), f"{index + 1:02d}", font=_font(True, 280), fill=(25, 33, 45))


def _scene_card(path, title, visual, index, image_path=None):
    canvas = Image.new("RGB", (W, H), BG)
    has_photo = False
    if image_path:
        try:
            photo = Image.open(image_path).convert("RGB")
            ratio = max(W / photo.width, H / photo.height)
            photo = photo.resize((int(photo.width * ratio), int(photo.height * ratio)), Image.Resampling.LANCZOS)
            x = (photo.width - W) // 2
            y = (photo.height - H) // 2
            photo = photo.crop((x, y, x + W, y + H))
            photo = ImageEnhance.Brightness(photo).enhance(0.68)
            canvas.paste(photo)
            has_photo = True
        except Exception as exc:
            print(f"Aviso: imagem inválida na cena {index + 1}: {exc}")

    if not has_photo:
        _fallback_graphic(canvas, index)

    # Dark lower gradient for legibility and subtle top vignette.
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(760, H):
        alpha = int(225 * ((y - 760) / (H - 760)))
        od.line((0, y, W, y), fill=(0, 0, 0, alpha))
    for y in range(0, 500):
        alpha = int(95 * (1 - y / 500))
        od.line((0, y, W, y), fill=(0, 0, 0, alpha))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((72, 112, 88, 246), radius=5, fill=ACCENT)
    draw.text((120, 130), f"ECONOMIA  /  {index + 1:02d}", font=_font(True, 27), fill=ACCENT)

    if index == 0:
        headline = str(title or visual).strip()
        font = _font(True, 61)
        lines = _wrap_pixels(draw, headline, font, 900)[:3]
        y = 1300 if len(lines) <= 2 else 1230
        for line in lines:
            draw.text((78, y), line, font=font, fill=WHITE, stroke_width=1, stroke_fill=(0, 0, 0))
            y += 82
    else:
        label = _visual_label(visual)
        font = _font(True, 52)
        lines = _wrap_pixels(draw, label, font, 900)[:2]
        y = 1450
        for line in lines:
            draw.text((78, y), line, font=font, fill=WHITE, stroke_width=1, stroke_fill=(0, 0, 0))
            y += 68

    draw.text((80, 1800), "DOCUMENTÁRIO  •  NEGÓCIOS E DINHEIRO", font=_font(True, 23), fill=MUTED)
    canvas.save(path, quality=94)


def _probe_duration(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True
    )
    if result.returncode:
        raise RuntimeError("Não foi possível determinar a duração da narração.")
    return max(1.0, float(result.stdout.strip()))


def make_video(video, output_dir, index):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    base = output_dir / f"video_{index:02d}"
    audio = base.with_suffix(".mp3")
    mp4 = base.with_suffix(".mp4")

    generate_audio(video["narration"], str(audio))
    duration = _probe_duration(audio)

    visuals = video.get("visuals") or ["economia e negócios"] * 6
    visuals = [str(v) for v in visuals[:8]]
    if len(visuals) < 5:
        visuals.extend(["mercado financeiro"] * (5 - len(visuals)))

    assets, credits = find_scene_images(visuals, output_dir / f"media_{index:02d}")
    segment = duration / len(visuals)
    clips = []

    for i, visual in enumerate(visuals):
        still = output_dir / f"scene_{index:02d}_{i:02d}.jpg"
        clip = output_dir / f"scene_{index:02d}_{i:02d}.mp4"
        image_path = (assets[i] or {}).get("path") if i < len(assets) and assets[i] else None
        _scene_card(still, video["title"], visual, i, image_path)

        frames = max(1, round(segment * 30))
        # Slow, centered 5% Ken Burns move. Explicit frame count prevents drift.
        vf = (
            "scale=1200:2134:force_original_aspect_ratio=increase,"
            "crop=1200:2134,"
            f"zoompan=z='min(1+0.00025*on,1.05)':"
            "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s=1080x1920:fps=30,format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(still),
            "-vf", vf, "-frames:v", str(frames), "-an",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(clip)
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"FFmpeg falhou na cena {i + 1}: {result.stderr[-1800:]}")
        clips.append(clip)

    concat_file = output_dir / f"concat_{index:02d}.txt"
    concat_file.write_text("".join(f"file '{p.resolve()}'\n" for p in clips), encoding="utf-8")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-shortest", "-movflags", "+faststart", str(mp4)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"Erro ao finalizar vídeo: {result.stderr[-2500:]}")

    credits_path = output_dir / f"credits_{index:02d}.json"
    credits_path.write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    if not mp4.exists() or mp4.stat().st_size == 0:
        raise RuntimeError("O vídeo MP4 não foi criado.")
    return str(mp4)
