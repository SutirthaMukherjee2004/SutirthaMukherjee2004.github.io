"""Makes movies light enough for a web page.

A page shows the poster and, once the card is in view, plays the loop: a small silent copy. The movie itself
loads when somebody opens it, and starts at once because its index is at the front ("fast start").
"""
import re
import shutil
import subprocess

from config import BROWSER

VIDEOS = {".mp4", ".mov", ".webm", ".avi", ".mpg", ".mpeg", ".mkv", ".m4v"}
TARGET_BYTES = 40 * 1024 * 1024  # movies above this are compressed
MAX_BITRATE = 4_000_000
POSTER_SIZE = (420, 420)
LOOP_SIZE = 420
LOOP_SECONDS = 70  # of a longer movie, the loop shows the middle


class MovieError(Exception):
    pass


def ffmpeg_program():
    """The copy that comes with imageio-ffmpeg, else the one of the system."""
    if BROWSER:
        raise MovieError("movies are converted by the program on your computer; please add this one there")
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        program = shutil.which("ffmpeg")
    if not program:
        raise MovieError("this server cannot convert movies")
    return program


def ffmpeg(*args):
    command = [ffmpeg_program(), "-hide_banner", "-nostdin", "-y", *map(str, args)]
    return subprocess.run(command, capture_output=True, text=True, errors="replace")


def probe(path):
    """Length in seconds and codec of the first video stream."""
    report = ffmpeg("-i", path).stderr
    length = re.search(r"Duration: (\d+):(\d+):([\d.]+)", report)
    codec = re.search(r"Video: (\w+).*?(yuv\w+)", report)
    if not length or not codec:
        raise MovieError("this is not a movie that can be read")
    hours, minutes, seconds = length.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds), codec.groups()


def make_streamable(source, target):
    """Write an .mp4 every browser plays. Loses no quality unless the movie is too big or too old."""
    seconds, codec = probe(source)
    if codec == ("h264", "yuv420p") and source.stat().st_size <= TARGET_BYTES:
        done = ffmpeg("-i", source, "-map", "0:v:0", "-map", "0:a?", "-c:v", "copy", "-c:a", "aac",
                      "-movflags", "+faststart", target)
    else:
        rate = int(min(MAX_BITRATE, TARGET_BYTES * 8 * 0.9 / max(seconds, 1)))
        done = ffmpeg("-i", source, "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast",
                      "-crf", "21", "-maxrate", rate, "-bufsize", 2 * rate, "-pix_fmt", "yuv420p",
                      "-vf", "scale='min(1280,iw)':-2,crop=trunc(iw/2)*2:trunc(ih/2)*2",
                      "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", target)
    if done.returncode:
        target.unlink(missing_ok=True)
        raise MovieError("the movie could not be converted")


def make_poster(movie, target, second=None):
    """A small picture, the whole frame, from the middle of the movie or from the given second."""
    seconds, _ = probe(movie)
    width, height = POSTER_SIZE
    done = ffmpeg("-ss", seconds / 2 if second is None else second, "-i", movie, "-frames:v", "1", "-vf",
                  f"scale={width}:{height}:force_original_aspect_ratio=decrease", target)
    if done.returncode or not target.exists():
        raise MovieError("no poster could be made")


def make_loop(movie, target, speed=1):
    """The small silent copy that plays by itself on a page: a few hundred kilobytes."""
    seconds, _ = probe(movie)
    target.parent.mkdir(parents=True, exist_ok=True)
    start = max(0, (seconds - LOOP_SECONDS) / 2)
    done = ffmpeg("-ss", start, "-t", LOOP_SECONDS, "-i", movie, "-an", "-map", "0:v:0", "-c:v", "libx264",
                  "-preset", "slow", "-crf", "30", "-maxrate", "420k", "-bufsize", "840k", "-pix_fmt", "yuv420p",
                  "-vf", f"setpts=PTS/{speed},fps=20,scale={LOOP_SIZE}:{LOOP_SIZE}:force_original_aspect_ratio=decrease,"
                         "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart", target)
    if done.returncode:
        target.unlink(missing_ok=True)
        raise MovieError("no loop could be made")
