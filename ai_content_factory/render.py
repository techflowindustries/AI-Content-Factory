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



def _srt_timestamp(seconds):
    milliseconds = max(0, round(float(seconds) * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"


def _write_captions(word_times, duration, output_path):
    """Create readable phrase captions aligned to Edge TTS word boundaries."""
    words = [
        item for item in word_times
        if item.get("text") and 0 <= float(item.get("start", -1)) < duration
    ]
    if not words:
        return None

    groups = []
    current = []
    for item in words:
        token = str(item["text"]).strip()
        if not token:
            continue
        if current:
            previous = current[-1]
            pause = float(item["start"]) - (
                float(previous["start"]) + float(previous.get("duration", 0))
            )
            previous_text = str(previous["text"]).strip()
            if len(current) >= 5 or pause > 0.42 or re.search(r"[.!?;:]$", previous_text):
                groups.append(current)
                current = []
        current.append(item)
    if current:
        groups.append(current)

    lines = []
    for number, group in enumerate(groups, start=1):
        text = " ".join(str(item["text"]).strip() for item in group)
        start = max(0.0, float(group[0]["start"]) - 0.035)
        last = group[-1]
        end = min(
            duration,
            float(last["start"]) + max(0.12, float(last.get("duration", 0))) + 0.16
        )
        if end - start < 0.35:
            end = min(duration, start + 0.55)
        if end <= start:
            continue
        lines.extend([
            str(number),
            f"{_srt_timestamp(start)} --> {_srt_timestamp(end)}",
            text,
            ""
        ])
    if not lines:
        return None
    output_path.write_text("\\n".join(lines), encoding="utf-8")
    return output_path

def make_video(video, output_dir, index):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    base = output_dir / f"video_{index:02d}"
    audio = base.with_suffix(".mp3")
    mp4 = base.with_suffix(".mp4")

    # Edge TTS supplies real word timestamps; scene cuts are aligned to spoken words.
    word_times = generate_audio(video["narration"], str(audio))
    duration = _probe_duration(audio)

    visuals = video.get("visuals") or ["economia e negócios"] * 6
    visuals = [str(v) for v in visuals[:8]]
    if len(visuals) < 5:
        visuals.extend(["mercado financeiro"] * (5 - len(visuals)))

    assets, credits = find_scene_images(visuals, output_dir / f"media_{index:02d}")
    valid_words = [w for w in word_times if w.get("text") and 0 <= w.get("start", -1) < duration]
    scene_count = len(visuals)
    scene_durations = []

    if len(valid_words) >= scene_count:
        # Divide the spoken words into narrative-sized groups, using TTS timestamps.
        for i in range(scene_count):
            left = round(i * len(valid_words) / scene_count)
            right = round((i + 1) * len(valid_words) / scene_count)
            start_time = 0.0 if i == 0 else valid_words[left]["start"]
            end_time = duration if i == scene_count - 1 else valid_words[right]["start"]
            scene_durations.append(max(1.2, end_time - start_time))
        # Normalize tiny timestamp rounding differences to the exact audio duration.
        scale = duration / sum(scene_durations)
        scene_durations = [d * scale for d in scene_durations]
        print(f"Sincronização: {len(valid_words)} palavras alinhadas em {scene_count} cenas.")
    else:
        scene_durations = [duration / scene_count] * scene_count
        print("Aviso: TTS não forneceu marcações suficientes; usando divisão uniforme.")

    transition = min(0.42, max(0.25, duration / (scene_count * 5)))
    transition_names = ["fade", "smoothleft", "dissolve", "wipeleft", "fade", "smoothleft", "dissolve"]
    clips = []
    clip_durations = []

    for i, visual in enumerate(visuals):
        still = output_dir / f"scene_{index:02d}_{i:02d}.jpg"
        clip = output_dir / f"scene_{index:02d}_{i:02d}.mp4"
        image_path = (assets[i] or {}).get("path") if i < len(assets) and assets[i] else None
        _scene_card(still, video["title"], visual, i, image_path)

        clip_duration = scene_durations[i] + (transition if i < scene_count - 1 else 0)
        clip_durations.append(clip_duration)
        frames = max(2, round(clip_duration * 30))
        vf = (
            "scale=1200:2134:force_original_aspect_ratio=increase,"
            "crop=1200:2134,"
            "zoompan=z='min(1+0.00018*on,1.045)':"
            "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s=1080x1920:fps=30,"
            "setsar=1,format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(still),
            "-vf", vf, "-frames:v", str(frames), "-an", "-r", "30",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(clip)
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"FFmpeg falhou na cena {i + 1}: {result.stderr[-1800:]}")
        clips.append(clip)

    # Professional, restrained transitions. Overlap is accounted for so the final
    # video duration remains aligned with the narration rather than cutting it short.
    inputs = "".join(f"-i '{p.resolve()}' " for p in clips)
    filters = []
    previous = "[0:v]"
    elapsed = clip_durations[0]
    for i in range(1, len(clips)):
        offset = max(0.0, elapsed - transition)
        output_label = f"[v{i}]"
        transition_name = transition_names[(i - 1) % len(transition_names)]
        filters.append(
            f"{previous}[{i}:v]xfade=transition={transition_name}:"
            f"duration={transition:.3f}:offset={offset:.3f}{output_label}"
        )
        previous = output_label
        elapsed = elapsed + clip_durations[i] - transition

    filter_complex = ";".join(filters)

    # Burn in concise, narration-synchronized captions to occupy the frame
    # with useful information while preserving the documentary image.
    captions = _write_captions(
        valid_words, duration, output_dir / f"captions_{index:02d}.srt"
    )
    final_video_label = previous
    if captions:
        subtitle_path = str(captions.resolve()).replace("\\\\", "/").replace(":", "\\\\:")
        style = (
            "FontName=DejaVu Sans,FontSize=58,Bold=1,"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&HCC000000,"
            "BorderStyle=1,Outline=4,Shadow=1,Alignment=2,MarginV=300"
        )
        filters.append(
            f"{previous}subtitles=filename='{subtitle_path}':"
            f"force_style='{style}'[captioned]"
        )
        filter_complex = ";".join(filters)
        final_video_label = "[captioned]"
        print(f"Legendas sincronizadas: {len(groups) if 'groups' in locals() else 'frases'} blocos.")

    cmd = ["ffmpeg", "-y"]
    for clip in clips:
        cmd += ["-i", str(clip)]
    cmd += ["-i", str(audio)]
    cmd += [
        "-filter_complex", filter_complex,
        "-map", final_video_label, "-map", f"{len(clips)}:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        # Force broadly supported 8-bit 4:2:0 H.264 for browsers, phones and editors.
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level:v", "4.1",
        "-r", "30", "-fps_mode", "cfr",
        "-color_range", "tv", "-colorspace", "bt709",
        "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-profile:a", "aac_low", "-b:a", "192k",
        "-ar", "48000", "-ac", "2",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-t", f"{duration:.3f}", "-movflags", "+faststart",
        "-video_track_timescale", "90000", str(mp4)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"Erro ao finalizar vídeo com transições: {result.stderr[-3000:]}")

    credits_path = output_dir / f"credits_{index:02d}.json"
    credits_path.write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    if not mp4.exists() or mp4.stat().st_size == 0:
        raise RuntimeError("O vídeo MP4 não foi criado.")
    return str(mp4)
