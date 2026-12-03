"""Lossless MP4 metadata cleaner and optional EBU R128 loudness calibrator.

Strips container/stream encoder fingerprints (e.g. Lavf/Lavc/libx264) while
copying the H.264 video bitstream losslessly (-c:v copy), enforcing +faststart
(moov before mdat), setting clean title/artist tags, and optionally normalizing
AAC audio to a target LUFS using volume + alimiter.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

FFMPEG_BIN = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE_BIN = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "ffprobe"
QA_SCRIPT = Path(__file__).resolve().parent / "qa.py"

DEFAULT_TITLE = "星尘标尺：多普勒效应在北斗卫星导航系统中的应用"
DEFAULT_ARTIST = ""
FORBIDDEN_TAG_SUBSTRS = ("lavf", "lavc", "libx264", "ffmpeg", "handbrake")


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a subprocess and raise on non-zero exit code."""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr}")
    return proc


def probe_mp4(path: Path) -> dict:
    """Return ffprobe format and stream metadata as a dict."""
    proc = run_cmd([FFPROBE_BIN, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    return json.loads(proc.stdout)


def check_faststart(path: Path) -> tuple[bool, list[str]]:
    """Inspect top-level MP4 atoms to confirm moov appears before mdat."""
    atoms: list[str] = []
    file_size = path.stat().st_size
    with path.open("rb") as fh:
        offset = 0
        while offset + 8 <= file_size:
            fh.seek(offset)
            header = fh.read(8)
            if len(header) < 8:
                break
            size32, box_type = struct.unpack(">I4s", header)
            name = box_type.decode("ascii", errors="replace")
            atoms.append(name)
            if size32 == 1:
                ext = fh.read(8)
                if len(ext) < 8:
                    break
                box_size = struct.unpack(">Q", ext)[0]
            elif size32 == 0:
                box_size = file_size - offset
            else:
                box_size = size32
            if box_size < 8:
                break
            offset += box_size
    has_moov = "moov" in atoms
    has_mdat = "mdat" in atoms
    ok = has_moov and has_mdat and atoms.index("moov") < atoms.index("mdat")
    return ok, atoms


def measure_lufs(path: Path) -> dict[str, float]:
    """Measure integrated LUFS, LRA, and true peak using ffmpeg ebur128."""
    proc = subprocess.run(
        [FFMPEG_BIN, "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ebur128 failed on {path}:\n{proc.stderr}")
    summary_idx = proc.stderr.rfind("Summary:")
    tail = proc.stderr[summary_idx:] if summary_idx != -1 else proc.stderr
    m_i = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", tail)
    m_lra = re.search(r"LRA:\s*(-?\d+(?:\.\d+)?)\s*LU", tail)
    m_pk = re.search(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", tail)
    if not (m_i and m_lra and m_pk):
        raise RuntimeError(f"Could not parse ebur128 summary for {path}:\n{tail}")
    return {
        "lufs": float(m_i.group(1)),
        "lra": float(m_lra.group(1)),
        "true_peak_db": float(m_pk.group(1)),
    }


def collect_encoder_traces(info: dict) -> list[str]:
    """Find any encoder/library fingerprints in container or stream tags."""
    hits: list[str] = []
    fmt_tags = info.get("format", {}).get("tags", {}) or {}
    for k, v in fmt_tags.items():
        val_l = f"{k}={v}".lower()
        if k.lower() == "encoder" or any(sub in val_l for sub in FORBIDDEN_TAG_SUBSTRS):
            hits.append(f"format.{k}={v}")
    for idx, stream in enumerate(info.get("streams", [])):
        st_tags = stream.get("tags", {}) or {}
        for k, v in st_tags.items():
            val_l = f"{k}={v}".lower()
            if k.lower() == "encoder" or any(sub in val_l for sub in FORBIDDEN_TAG_SUBSTRS):
                hits.append(f"stream[{idx}].{k}={v}")
    return hits


def process_mp4(
    src_path: Path,
    *,
    title: str = DEFAULT_TITLE,
    artist: str = DEFAULT_ARTIST,
    gain_db: float | None = None,
    target_lufs: float | None = None,
    lufs_tol: float = 0.3,
    run_qa: bool = True,
) -> dict:
    """Clean metadata losslessly (and optionally calibrate audio LUFS) in-place."""
    if not src_path.is_file():
        raise FileNotFoundError(f"Missing MP4: {src_path}")

    pre_lufs = measure_lufs(src_path)
    applied_gain_db: float | None = gain_db
    if applied_gain_db is None and target_lufs is not None:
        delta = target_lufs - pre_lufs["lufs"]
        if abs(delta) > lufs_tol:
            applied_gain_db = round(delta, 2)

    tmp_path = src_path.with_name(f"{src_path.stem}.clean_tmp.mp4")
    if tmp_path.exists():
        tmp_path.unlink()

    cmd = [
        FFMPEG_BIN,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src_path),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-c:v",
        "copy",
    ]
    if applied_gain_db is not None and abs(applied_gain_db) > 1e-4:
        cmd.extend(
            [
                "-af",
                f"volume={applied_gain_db:.2f}dB,alimiter=limit=0.89:attack=5:release=50:level=disabled",
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-ar",
                "48000",
                "-ac",
                "2",
            ]
        )
    else:
        cmd.extend(["-c:a", "copy"])

    cmd.extend(
        [
            "-map_metadata",
            "-1",
            "-map_metadata:s:v",
            "-1",
            "-map_metadata:s:a",
            "-1",
            "-fflags",
            "+bitexact",
            "-flags:v",
            "+bitexact",
            "-flags:a",
            "+bitexact",
            "-metadata",
            f"title={title}",
            "-metadata",
            f"artist={artist}",
            "-movflags",
            "+faststart",
            str(tmp_path),
        ]
    )

    try:
        run_cmd(cmd)
        info = probe_mp4(tmp_path)
        traces = collect_encoder_traces(info)
        if traces:
            raise RuntimeError(f"Metadata traces survived clean remux on {tmp_path}: {traces}")
        faststart_ok, atoms = check_faststart(tmp_path)
        if not faststart_ok:
            raise RuntimeError(f"Faststart check failed on {tmp_path}; atoms={atoms}")
        post_lufs = measure_lufs(tmp_path)
        if target_lufs is not None and abs(post_lufs["lufs"] - target_lufs) > lufs_tol:
            raise RuntimeError(
                f"Post LUFS {post_lufs['lufs']} outside {target_lufs}±{lufs_tol} on {tmp_path}"
            )
        if target_lufs is not None and post_lufs["true_peak_db"] > -1.0:
            raise RuntimeError(f"Post True Peak {post_lufs['true_peak_db']} dBFS exceeds -1.0 on {tmp_path}")

        if run_qa and QA_SCRIPT.is_file():
            run_cmd([sys.executable, str(QA_SCRIPT), str(tmp_path)])

        os.replace(tmp_path, src_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    return {
        "file": str(src_path),
        "size_bytes": src_path.stat().st_size,
        "faststart_atoms": atoms,
        "format_tags": info.get("format", {}).get("tags", {}),
        "stream_tags": [s.get("tags", {}) for s in info.get("streams", [])],
        "applied_gain_db": applied_gain_db,
        "pre_lufs": pre_lufs,
        "post_lufs": post_lufs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean MP4 encoder metadata and optionally calibrate LUFS.")
    parser.add_argument("mp4", type=Path, help="Target MP4 path to process in-place atomically.")
    parser.add_argument("--title", default=DEFAULT_TITLE)
    parser.add_argument("--artist", default=DEFAULT_ARTIST)
    parser.add_argument("--gain-db", type=float, default=None, help="Explicit dB gain before limiter.")
    parser.add_argument("--target-lufs", type=float, default=None, help="Auto-calibrate audio to target LUFS.")
    parser.add_argument("--no-qa", action="store_true", help="Skip running tools/qa.py.")
    args = parser.parse_args()

    res = process_mp4(
        args.mp4.resolve(),
        title=args.title,
        artist=args.artist,
        gain_db=args.gain_db,
        target_lufs=args.target_lufs,
        run_qa=not args.no_qa,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
