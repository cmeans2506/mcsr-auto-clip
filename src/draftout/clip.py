from pathlib import Path

import signals
from config import config
from draftout.draftout_service import MatchData
from ffmpeg_service import ffmpeg_service


def clip_match(match: MatchData, video_path: Path) -> Path:
    stat = video_path.stat()
    delay = getattr(stat, "st_birthtime", stat.st_mtime) - match.completedAt / 1000
    output = config.base_dir / "draftout" / str(match.id) / f"video{video_path.suffix}"
    output.parent.mkdir(parents=True, exist_ok=True)
    duration = match.durationMs / 1000
    extra = config.extra_seconds_draftout
    buffer_length = ffmpeg_service.replay_duration(video_path)
    # Both bounds are measured backwards from the last frame.
    start = min(buffer_length, delay + duration + extra)
    end = max(0, delay - extra)
    if start <= end or delay >= buffer_length or delay + duration <= 0:
        raise ValueError("Draftout match is outside the OBS replay buffer")
    ffmpeg_service.cut_from_end(video_path, output, seconds=round(start, 6), duration=round(start - end, 6))
    signals.clip_completed.send(data=output.name)
    return output
