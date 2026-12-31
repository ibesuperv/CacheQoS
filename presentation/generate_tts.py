#!/usr/bin/env python3
"""Generate neural voiceover MP3s + exact word/sentence timing JSON using edge-tts.

Run with Python 3.10 (where edge-tts is installed).
"""

import argparse
import asyncio
import json
import subprocess
from pathlib import Path
import edge_tts

HERE = Path(__file__).resolve().parent
SCENES_JSON = HERE / 'scenes_data.json'
AUDIO_DIR = HERE / 'audio'


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            'ffprobe', '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1',
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


async def synth_scene(scene: dict, voice: str, rate: str, audio_dir: Path):
    out_mp3 = audio_dir / f"{scene['id']}.mp3"
    out_meta = audio_dir / f"{scene['id']}.timing.json"

    comm = edge_tts.Communicate(
        text=scene['narration_tts'],
        voice=voice,
        rate=rate,
        boundary='SentenceBoundary',
    )
    sentences = []
    with out_mp3.open('wb') as fh:
        async for chunk in comm.stream():
            if chunk['type'] == 'audio':
                fh.write(chunk['data'])
            elif chunk['type'] == 'SentenceBoundary':
                # offset/duration in 100-nanosecond ticks
                sentences.append({
                    'start_sec': chunk['offset'] / 1e7,
                    'duration_sec': chunk['duration'] / 1e7,
                    'end_sec': (chunk['offset'] + chunk['duration']) / 1e7,
                    'text': chunk['text'],
                })

    dur = ffprobe_duration(out_mp3)
    out_meta.write_text(
        json.dumps({'id': scene['id'], 'duration_sec': dur, 'sentences': sentences}, indent=2),
        encoding='utf-8',
    )
    print(f"[TTS OK] {scene['id']:<24} {dur:6.2f}s  ({len(sentences)} sentences, {out_mp3.stat().st_size:,} B)")
    return dur


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenes', default=str(SCENES_JSON))
    parser.add_argument('--audio-dir', default=str(AUDIO_DIR))
    args = parser.parse_args()
    scenes_path = Path(args.scenes)
    audio_dir = Path(args.audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(scenes_path.read_text(encoding='utf-8'))
    voice = cfg['voice']
    rate = cfg.get('rate', '+0%')
    total = 0.0
    print(f"Synthesizing {len(cfg['scenes'])} scenes with voice={voice}, rate={rate} -> {audio_dir}...")
    for sc in cfg['scenes']:
        total += await synth_scene(sc, voice, rate, audio_dir)
    mins = int(total // 60)
    secs = total - mins * 60
    print(f"\n[DONE] Total narration duration: {total:.2f}s ({mins}:{secs:04.1f})")


if __name__ == '__main__':
    asyncio.run(main())
