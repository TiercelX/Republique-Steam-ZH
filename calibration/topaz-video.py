import argparse
from fractions import Fraction
import json
from pathlib import Path
import os
import struct
import subprocess
import tempfile


VIDEO_ONLY_USM = {
    "Ability_Delay", "Ability_Overload", "Ability_PatrolViz", "Ability_Ping",
    "Ability_Read", "Ability_Wiretap", "Ability_Xray",
}
CACHE = Path("Republique-ZH-backup-20421263") / "VideoPrototype" / "Enhanced"


def probe(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "stream=codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,r_frame_rate,nb_read_frames",
        "-of", "json", str(path),
    ])
    streams = json.loads(result)["streams"]
    video = next(stream for stream in streams if stream["codec_type"] == "video")
    return {
        "width": video["width"], "height": video["height"],
        "frames": int(video["nb_read_frames"]),
        "fps": video["r_frame_rate"] if Fraction(video["r_frame_rate"]) else video["avg_frame_rate"],
        "codec": video["codec_name"], "pixel_format": video["pix_fmt"],
        "audio": [stream["codec_name"] for stream in streams if stream["codec_type"] == "audio"],
    }


def video_packets(path):
    data = path.read_bytes()
    offset = 0
    while offset < len(data):
        kind, size = struct.unpack_from(">4sI", data, offset)
        payload = offset + 8
        end = payload + size
        if size < 8 or end > len(data):
            raise ValueError(f"Invalid USM chunk at {offset}: {path.name}")
        if kind == b"@SFV" and data[payload + 7] == 0:
            start = payload + data[payload + 1]
            stop = end - struct.unpack_from(">H", data, payload + 2)[0]
            if not payload <= start <= stop <= end:
                raise ValueError(f"Invalid video payload at {offset}: {path.name}")
            if start < stop:
                yield data[start:stop]
        offset = end


def convert(target, arguments, validate, data=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="video-", dir=target.parent) as temp:
        staged = Path(temp) / target.name
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", *arguments, str(staged),
        ], input=data, check=True)
        validate(probe(staged))
        os.replace(staged, target)


def validate_video(actual, expected, size_preserved):
    if actual["frames"] != expected["frames"] or Fraction(actual["fps"]) != Fraction(expected["fps"]):
        raise ValueError(f"Frame count or frame rate changed: {expected} -> {actual}")
    actual_aspect = Fraction(actual["width"], actual["height"])
    expected_aspect = Fraction(expected["width"], expected["height"])
    if size_preserved:
        correct_size = (actual["width"], actual["height"]) == (expected["width"], expected["height"])
    else:
        correct_size = abs(actual_aspect / expected_aspect - 1) <= Fraction(1, 200)
    if not correct_size or len(actual["audio"]) != len(expected["audio"]):
        raise ValueError(f"Unexpected dimensions or audio track count: {expected} -> {actual}")


def validate_export(actual, expected):
    validate_video(actual, expected, size_preserved=True)
    if (actual["codec"] != "ffv1" or actual["pixel_format"] != expected["pixel_format"] or
            actual["audio"] != ["pcm_s16le"] * len(expected["audio"])):
        raise ValueError(f"Unexpected Topaz source format: {actual}")


def export(game, folder):
    streams = game / "Republique_Data" / "StreamingAssets"
    clips = sorted(streams.glob("*.usm"))
    if len(clips) != 33:
        raise ValueError(f"Expected 33 USM files for this Steam build, found {len(clips)}.")
    for source in clips:
        expected = probe(source)
        target = folder / "To Topaz" / (source.stem + ".mkv")
        if target.is_file():
            validate_export(probe(target), expected)
            print(f"Verified existing {target.name}", flush=True)
            continue
        if source.stem in VIDEO_ONLY_USM:
            if expected["audio"] or expected["codec"] != "mpeg1video":
                raise ValueError(f"Unexpected streams in {source.name}.")
            arguments = ["-f", "mpegvideo", "-r", expected["fps"], "-i", "pipe:0"]
            data = b"".join(video_packets(source))
        else:
            arguments = ["-i", str(source)]
            data = None
        convert(target, [
            *arguments, "-map", "0:v:0", "-map", "0:a?", "-c:v", "ffv1",
            "-level", "3", "-threads", "4", "-fps_mode", "passthrough", "-c:a", "pcm_s16le",
        ], lambda actual: validate_export(actual, expected), data)
        print(f"Exported {target.name} ({expected['frames']} frames, {expected['fps']} fps)", flush=True)
    (folder / "From Topaz").mkdir(exist_ok=True)


def import_enhanced(game, folder):
    inputs = folder / "From Topaz"
    clips = sorted(path for path in inputs.iterdir() if path.suffix.lower() in {".mkv", ".mov", ".mp4"})
    if not clips:
        raise ValueError(f"No processed video found in {inputs}.")
    if len({clip.stem.lower() for clip in clips}) != len(clips):
        raise ValueError("Keep one processed file per clip.")
    for enhanced in clips:
        reference = folder / "To Topaz" / (enhanced.stem + ".mkv")
        expected = probe(reference)
        processed = probe(enhanced)
        validate_video({**processed, "audio": expected["audio"]}, expected, size_preserved=False)
        target = game / CACHE / (enhanced.stem + ".mp4")
        convert(target, [
            "-i", str(enhanced), "-i", str(reference),
            "-map", "0:v:0", "-map", "1:a?", "-c:v", "libx264", "-preset", "fast",
            "-crf", "17", "-pix_fmt", "yuv420p", "-fps_mode", "passthrough",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        ], lambda actual: validate_video(actual, expected, size_preserved=False))
        print(f"Imported {target}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare local République media for Topaz or import enhanced copies.")
    parser.add_argument("action", choices=["export", "import"])
    parser.add_argument("game", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    (export if args.action == "export" else import_enhanced)(args.game.resolve(strict=True), args.folder.resolve())
