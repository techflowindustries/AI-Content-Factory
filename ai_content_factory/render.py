import json
import os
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


def _scene_card(path, title, visual, index, image_path=None):
    canvas = Image.new("RGB", (W, H), BG)
    if image_path:
        try:
            photo = Image.open(image_path).convert("RGB")
            ratio = max(W / photo.width, H / photo.height)
            photo = photo.resize((int(photo.width * ratio), int(photo.height * ratio)))
            x = (photo.width - W) // 2
            y = (photo.height - H) // 2
            photo = photo.crop((x, y, x + W, y + H))
            photo = ImageEnhance.Brightness(photo).enhance(0.48)
            canvas.paste(photo)
        except Exception:
            image_path = None

    draw = ImageDraw.Draw(canvas, "RGBA")
    # Dark lower gradient for legibility.
    for y in range(980, H):
        alpha = int(215 * (y - 980) / (H - 980))
        draw.rectangle((0, y, W, y + 1), fill=(0, 0, 0, alpha))
    draw.rectangle((72, 120, 88, 260), fill=ACCENT + (255,))
    draw.text((120, 125), f"ECONOMIA  /  {index + 1:02d}", font=_font(True, 27), fill=ACCENT)
    headline = (title or visual).strip()
    lines = textwrap.wrap(headline, width=24)[:4]
    y = 1270
    for line in lines:
        draw.text((78, y), line, font=_font(True, 65), fill=WHITE, stroke_width=1, stroke_fill=(0,0,0,120))
        y += 82
    draw.text((80, 1770), "DOCUMENTÁRIO  •  NEGÓCIOS E DINHEIRO", font=_font(True, 23), fill=MUTED)
    canvas.save(path, quality=92)


def _probe_duration(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                            capture_output=True, text=True)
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

    visuals = video.get("visuals") or [video["title"]] * 5
    visuals = visuals[:12]
    assets, credits = find_scene_images(visuals, output_dir / f"media_{index:02d}")
    segment = duration / len(visuals)
    clips = []
    for i, visual in enumerate(visuals):
        still = output_dir / f"scene_{index:02d}_{i:02d}.jpg"
        clip = output_dir / f"scene_{index:02d}_{i:02d}.mp4"
        _scene_card(still, video["title"] if i == 0 else visual, visual, i, (assets[i] or {}).get("path") if assets[i] else None)
        frames = max(1, round(segment * 30))
        zoom = "min(zoom+0.0008,1.08)"
        vf = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='{zoom}':d={frames}:s=1080x1920:fps=30,format=yuv420p"
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", str(still), "-t", f"{segment:.3f}",
               "-vf", vf, "-an", "-c:v", "libx264", "-preset", "ultrafast", str(clip)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"FFmpeg falhou na cena {i + 1}: {result.stderr[-1800:]}")
        clips.append(clip)

    concat_file = output_dir / f"concat_{index:02d}.txt"
    concat_file.write_text("".join(f"file '{p.resolve()}'\n" for p in clips), encoding="utf-8")
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-i", str(audio),
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", str(mp4)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"Erro ao finalizar vídeo: {result.stderr[-2500:]}")
    credits_path = output_dir / f"credits_{index:02d}.json"
    credits_path.write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    if not mp4.exists() or mp4.stat().st_size == 0:
        raise RuntimeError("O vídeo MP4 não foi criado.")
    return str(mp4)
