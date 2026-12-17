"""Make time-labelled contact sheets and inspect a loop or a particular cut.

    python scripts/review_video.py film.mp4 --out proofs/film --loop --at 3.2

Takes a local clip, ffmpeg, ffprobe and Pillow. No browser or model needed.
Frame numbers start at zero in the encoded file. Times are relative to its first video frame.
"""
import argparse
import bisect
import json
import math
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

COLS, ROWS = 6, 5
SIDE = 4  # consecutive frames on each side of a join
PAPER, INK, ACCENT = '#f6f0e2', '#272331', '#ae402a'


def probe(path, entries, *args):
    cmd = ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file', *args,
           '-show_entries', entries, '-of', 'json', str(path)]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode or result.stderr:
        raise ValueError(result.stderr.decode(errors='replace').strip() or 'ffprobe failed')
    return json.loads(result.stdout)


def timeline(path):
    info = probe(path, 'stream=index,codec_name,codec_type,width,height,sample_aspect_ratio,'
                 'avg_frame_rate,duration:stream_disposition=attached_pic:stream_side_data=rotation:format=duration')
    streams = info.get('streams', [])
    video = next((s for s in streams if s['codec_type'] == 'video'
                  and not s.get('disposition', {}).get('attached_pic')), None)
    if not video:
        raise ValueError('No video track to review')
    audio = [s['codec_name'] for s in streams if s['codec_type'] == 'audio']
    # Use decoded presentation times. An average frame rate gives wrong labels on variable-rate footage.
    frames = probe(path, 'frame=best_effort_timestamp_time', '-threads', '4', '-select_streams', str(video['index']))
    times = [float(f.get('best_effort_timestamp_time', 'nan')) for f in frames.get('frames', [])]
    if not times or not all(map(math.isfinite, times)) or any(a > b for a, b in zip(times, times[1:])):
        raise ValueError('Cannot read ordered frame times. Remux the clip with presentation timestamps.')
    times = [round(t - times[0], 6) for t in times]
    duration = video.get('duration', info.get('format', {}).get('duration'))
    return video, audio, times, float(duration) if duration else None


def thumb_size(video):
    w, h = video['width'], video['height']
    sar = video.get('sample_aspect_ratio', '1:1')
    if sar not in ('N/A', '0:1'):
        w *= float(Fraction(sar.replace(':', '/')))
    if any(s.get('rotation', 0) % 180 == 90 for s in video.get('side_data_list', [])):
        w, h = h, w  # ffmpeg autorotates
    scale = min(236 / w, 260 / h)
    return max(1, round(w * scale)), max(1, round(h * scale))


def thumbnails(path, video, size, count, picks):
    """Decode in presentation order. Keep only one page plus the requested strips in memory."""
    w, h = size
    # Small fixed-size raw frames keep long clips off the command line and out of ffmpeg's expression parser.
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-protocol_whitelist', 'file', '-i', str(path),
           '-map', f"0:{video['index']}", '-vf', f'scale={w}:{h}:flags=area', '-fps_mode', 'passthrough',
           '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1']
    with tempfile.TemporaryFile() as errors, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errors) as proc:
        try:
            for i in range(count):
                raw = proc.stdout.read(w * h * 3)
                if len(raw) != w * h * 3:
                    break
                if i in picks:
                    yield i, Image.frombytes('RGB', size, raw)
            else:
                if not proc.stdout.read(1) and proc.wait() == 0:
                    return
            errors.seek(0)
            raise ValueError(errors.read().decode(errors='replace').strip() or 'Decoded frame count changed')
        finally:
            if proc.poll() is None:
                proc.kill()


def sheet(path, frames, times, cols, split=None):
    w, h = frames[0][1].size
    cw, ch = max(w, 144) + 10, h + 28
    img = Image.new('RGB', (cw * cols, ch * math.ceil(len(frames) / cols)), PAPER)
    draw = ImageDraw.Draw(img)
    for j, (i, frame) in enumerate(frames):
        x, y = j % cols * cw, j // cols * ch
        img.paste(frame, (x + (cw - w) // 2, y + 5))
        colour = ACCENT if split == j else INK
        if split == j:
            draw.rectangle((x - 2, y, x + 1, y + ch - 1), fill=ACCENT)
        draw.text((x + 6, y + h + 8), f'#{i}   {times[i]:.3f} s', fill=colour)
    img.save(path, quality=93, subsampling=0)


def difference(a, b):
    """Mean absolute change in 8-bit thumbnail RGB, for context only."""
    return round(sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3, 3)


def review(path, out, rate, loop, at):
    video, audio, times, duration = timeline(path)
    n = len(times)
    if loop and n < 2:
        raise ValueError('A loop comparison needs at least two frames')
    # First frame in each sampling interval. A held VFR frame is never invented twice.
    samples = [i for i, t in enumerate(times) if i == 0 or int(t * rate + 1e-6) > int(times[i - 1] * rate + 1e-6)]
    spans = {}
    for k, t in enumerate(at, 1):
        if not math.isfinite(t) or t < 0 or t >= (duration or times[-1] + 1e-6):
            raise ValueError(f'--at {t} is outside the clip')
        pivot = min(n - 1, bisect.bisect_left(times, t))
        spans[f'beat-{k:02}.jpg'] = list(range(max(0, pivot - SIDE), min(n, pivot + SIDE)))
    half = min(SIDE, n)
    if loop:
        spans['loop.jpg'] = list(range(n - half, n)) + list(range(half))
    keep = {i for indices in spans.values() for i in indices}
    thumbs, page, pages = {}, [], []
    wanted = set(samples)
    for i, frame in thumbnails(path, video, thumb_size(video), n, wanted | keep):
        if i in keep:
            thumbs[i] = frame
        if i in wanted:
            page.append((i, frame))
            if len(page) == COLS * ROWS or i == samples[-1]:
                pages.append(f'sheet-{len(pages) + 1:03}.jpg')
                sheet(out / pages[-1], page, times, min(COLS, len(page)))
                page.clear()

    report = dict(file=path.name, width=video['width'], height=video['height'], frames=n,
                  seconds=duration, average_fps=video.get('avg_frame_rate'), audio=audio,
                  samples=[[i, times[i]] for i in samples], sheets=pages, strips=spans)
    for name, indices in spans.items():
        frames = [(i, thumbs[i]) for i in indices]
        sheet(out / name, frames, times, len(indices), half if name == 'loop.jpg' else None)
    if loop:
        indices = spans['loop.jpg']
        changes = [difference(thumbs[a], thumbs[b]) for a, b in zip(indices, indices[1:])]
        report['loop_rgb'] = dict(before=changes[:half - 1], join=changes[half - 1], after=changes[half:])
    (out / 'review.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('clip', type=Path, help='local video file')
    parser.add_argument('--out', type=Path, help='fresh output directory (default <clip>-review)')
    parser.add_argument('--rate', type=float, default=2, help='samples per second on overview sheets (default 2)')
    parser.add_argument('--at', type=float, action='append', default=[], help='also inspect adjacent frames at SEC, repeatable')
    parser.add_argument('--loop', action='store_true', help='show the end running into the start')
    args = parser.parse_args()
    if not args.clip.is_file():
        parser.error('Expected a local video file')
    if not math.isfinite(args.rate) or args.rate <= 0:
        parser.error('--rate must be positive and finite')
    if not all(shutil.which(tool) for tool in ('ffmpeg', 'ffprobe')):
        parser.error('Install ffmpeg and ffprobe to review a clip')
    out = args.out or args.clip.with_name(args.clip.stem + '-review')
    try:
        if out.exists() and (not out.is_dir() or any(out.iterdir())):
            parser.error('Choose a new or empty --out directory to keep earlier reviews intact')
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            report = review(args.clip.resolve(), Path(tmp), args.rate, args.loop, args.at)
            out.mkdir(exist_ok=True)
            for src in Path(tmp).iterdir():
                with src.open('rb') as f, (out / src.name).open('xb') as dest:
                    shutil.copyfileobj(f, dest)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(f"{report['width']}x{report['height']}, {report['frames']} frames, "
          f"{report['average_fps']} fps, audio {', '.join(report['audio']) or 'none'}")
    print(f"{len(report['sheets'])} sheets and {len(report['strips'])} strips in {out}")
    if args.loop:
        d = report['loop_rgb']
        print(f"Thumbnail RGB change (0-255)  {d['before']} -> join {d['join']} -> {d['after']}")
        print('Compare movement across the marked join at playback speed. There is no fixed pass threshold.')


if __name__ == '__main__':
    main()
