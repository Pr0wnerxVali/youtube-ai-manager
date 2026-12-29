import asyncio
import json
import os
import subprocess
import time
from pathlib import Path

import yaml
from edge_tts import Communicate
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
TOKENS = ROOT / "tokens"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def load_config():
    with (ROOT / "channels/config.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)

def make_content(client, channel, scenes, seconds):
    prompt = f"""Create an original YouTube Short about {channel['niche']}.
Language: {channel.get('language', 'en')}. Spoken length: about {seconds} seconds.
Return ONLY JSON with title (max 90 chars), description, narration, and scenes
(array of exactly {scenes} concise on-screen captions, max 12 words each).
Be factual, useful, specific and original. No fabricated sources or statistics."""
    result = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "Write original, accurate educational short-form video content."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
    )
    data = json.loads(result.choices[0].message.content)
    if len(data.get("scenes", [])) != scenes:
        raise ValueError("AI output did not contain the configured number of scenes")
    return data

def get_font(size):
    path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return ImageFont.truetype(path, size) if Path(path).exists() else ImageFont.load_default()

def wrap(draw, text, fnt, max_width):
    lines, current = [], ""
    for word in text.split():
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines

def create_slides(captions, channel_name, folder, width, height):
    paths = []
    for i, caption in enumerate(captions, 1):
        img = Image.new("RGB", (width, height), (13, 22, 38))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((55, 170, width-55, height-170), radius=40,
                               fill=(25, 42, 65), outline=(85, 145, 190), width=4)
        draw.text((95, 245), channel_name[:32], font=get_font(34), fill=(130, 205, 255))
        fnt = get_font(62)
        lines = wrap(draw, caption, fnt, width-190)
        line_height = 82
        y = (height - len(lines)*line_height)//2
        for line in lines:
            draw.text((width//2, y), line, font=fnt, fill="white", anchor="mm")
            y += line_height
        draw.text((95, height-270), "Follow for more", font=get_font(30), fill=(190,210,225))
        path = folder / f"scene_{i:02d}.png"
        img.save(path)
        paths.append(path)
    return paths

async def make_voice(text, voice, path):
    await Communicate(text=text, voice=voice).save(str(path))

def render_video(slides, audio, target):
    folder = target.parent
    concat = folder / "slides.txt"
    # Use enough time per card, then trim to narration duration.
    with concat.open("w", encoding="utf-8") as f:
        for slide in slides:
            f.write(f"file '{slide.as_posix()}'\n")
            f.write(f"duration {max(3, 50/len(slides)):.3f}\n")
        f.write(f"file '{slides[-1].as_posix()}'\n")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
        "-i", str(audio), "-vf",
        "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
        "-c:v", "libx264", "-r", "30", "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart", str(target)
    ], check=True, capture_output=True)

def get_youtube(token_path):
    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
    if not creds.valid:
        raise RuntimeError(f"OAuth token invalid for {token_path.name}; authorize again")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)

def upload(service, video, content, cfg):
    body = {
        "snippet": {
            "title": content["title"][:100],
            "description": content["description"][:5000],
            "categoryId": str(cfg.get("category_id", "27")),
        },
        "status": {
            "privacyStatus": cfg.get("privacy_status", "private"),
            "selfDeclaredMadeForKids": bool(cfg.get("made_for_kids", False)),
        },
    }
    media = MediaFileUpload(str(video), mimetype="video/mp4", resumable=True)
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response["id"]

def main():
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("Missing OPENAI_API_KEY")
    OUT.mkdir(exist_ok=True)
    config = load_config()
    video_cfg = config["video"]
    client = OpenAI()
    errors = []
    for channel in config["channels"]:
        if not channel.get("enabled", True):
            continue
        token = TOKENS / f"{channel['id']}.json"
        if not token.exists():
            errors.append(f"{channel['id']}: token file missing")
            continue
        try:
            stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
            folder = OUT / channel["id"] / stamp
            folder.mkdir(parents=True, exist_ok=True)
            content = make_content(client, channel, int(video_cfg["scenes"]), int(video_cfg["target_seconds"]))
            (folder / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
            audio = folder / "narration.mp3"
            asyncio.run(make_voice(content["narration"], channel.get("voice", "en-US-AriaNeural"), audio))
            slides = create_slides(content["scenes"], channel["name"], folder,
                                   int(video_cfg["width"]), int(video_cfg["height"]))
            video = folder / "short.mp4"
            render_video(slides, audio, video)
            video_id = upload(get_youtube(token), video, content, video_cfg)
            print(f"SUCCESS {channel['id']}: https://youtube.com/shorts/{video_id}")
        except Exception as exc:
            errors.append(f"{channel['id']}: {type(exc).__name__}: {exc}")
            print(f"ERROR {errors[-1]}")
    if errors:
        raise SystemExit("\n".join(errors))

if __name__ == "__main__":
    main()
