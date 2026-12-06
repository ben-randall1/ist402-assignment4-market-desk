"""Build an explicitly edited 45s evidence video from actual browser screenshots.

No synthetic prices, model replies or audio are inserted. Screenshots are cropped,
held, and captioned; this is not an uninterrupted screen recording.
"""
import json
from pathlib import Path
import subprocess
import tempfile

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / 'docs/evidence'
FONT = Path('/System/Library/Fonts/Supplemental/Arial.ttf')
font = ImageFont.truetype(str(FONT), 21) if FONT.exists() else ImageFont.load_default(size=21)
small = ImageFont.truetype(str(FONT), 15) if FONT.exists() else ImageFont.load_default(size=15)

# Full-page captures are the originals; top offsets select readable 1280x720 shots.
scenes = [
    ('dashboard-4.3.jpg', 0, 6, 'Part 4.3: local Vue / FastAPI / SQLite workstation',
     'Actual November 12 Yahoo recording. Offline demonstration; displayed prices are not live.'),
    ('dashboard-4.3.jpg', 290, 6, 'Candles + observed volume + independent SMA 3 / 8 crossovers',
     'Receipt-time simulation freezes decisions; later chart corrections cannot rewrite fills.'),
    ('replay-4.3.jpg', 290, 2, 'Recorded receipt replay: start prefix',
     'Selected start/end captures from accelerated playback; source age stays visible.'),
    ('replay-progress-4.3.jpg', 290, 4, 'Recorded receipt replay: completed prefix',
     'Replay is historical. No generated prices, exchange-complete tape or live-data claim.'),
    ('backtest-4.3.jpg', 1250, 8, 'Frozen backtest: account, equity and later-quote paper fills',
     'The 200-receipt sample loses $4.69 after costs; no profitability claim.'),
    ('vision-audio-unavailable-4.3.jpg', 2535, 5, 'Checked AI fails closed: missing key, bot stopped, account unchanged',
     'AIDesk.decide records a response-time barrier; already-known quotes cannot fill AI orders.'),
    ('vision-audio-unavailable-4.3.jpg', 2535, 4, 'Process fix: AIPanel.vue watcher cleared replies on every snapshot',
     'Separate watched getters fixed it. Browser tests now cross multiple WebSocket refreshes.'),
    ('vision-audio-unavailable-4.3.jpg', 3120, 10, 'Chart PNG capture + visible live-speech failure',
     'No API key: live text, vision and two-way speech remain UNVERIFIED. No microphone opened.'),
]

output = EVIDENCE / 'demo-4.3.mp4'
with tempfile.TemporaryDirectory(prefix='market-video-') as directory:
    frame = 0
    for filename, top, seconds, title, detail in scenes:
        source = Image.open(EVIDENCE / filename).convert('RGB')
        shot = source.crop((0, top, 1280, top + 720))
        result = Image.new('RGB', (1280, 832), '#101613')
        result.paste(shot, (0, 0))
        draw = ImageDraw.Draw(result)
        draw.line((0, 721, 1280, 721), fill='#c4dfa2', width=2)
        draw.text((24, 738), title, font=font, fill='#e4efdb')
        draw.text((24, 775), detail, font=small, fill='#c4d5b7')
        draw.text((24, 807), 'EDITED BROWSER CAPTURES  |  ALL TRADING SIMULATED  |  NO LIVE AI/AUDIO VERIFICATION', font=small, fill='#98a990')
        for _ in range(seconds):
            result.save(Path(directory) / f'frame-{frame:03}.png')
            frame += 1
    assert frame == 45
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error', '-y',
                    '-framerate', '1', '-i', str(Path(directory) / 'frame-%03d.png'),
                    '-vf', 'fps=10', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart', str(output)], check=True)

reader = imageio_ffmpeg.read_frames(str(output))
metadata = next(reader)
decoded = sum(1 for _ in reader)
assert metadata['size'] == (1280, 832) and metadata['fps'] == 10 and decoded == 450
metadata.update(decoded_frames=decoded, evidence='Edited/cropped actual browser screenshots held with captions; no audio; not an uninterrupted recording; live AI unavailable')
(EVIDENCE / 'video-4.3.json').write_text(json.dumps(metadata, indent=2) + '\n')
print(json.dumps(metadata, indent=2))
