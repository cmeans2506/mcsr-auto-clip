from pathlib import Path
from uuid import UUID, uuid4

import signals
from config import config
from ffmpeg_service import ffmpeg_service
from rsg.paceman_service import LiveRunData


def clip_run(live_run: LiveRunData, video_path: Path, end_time: float) -> Path:
    folder = str(live_run.id)
    if not live_run.id:
        # Paceman may not have assigned a numeric ID yet.
        try:
            folder = str(UUID(live_run.worldId))
        except ValueError:
            folder = str(uuid4())
    directory = config.rsg_video_dir / folder
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / f"video{video_path.suffix}"
    start_time = (live_run.lastUpdated - live_run.eventList[-1].rta) / 1000
    stat = video_path.stat()
    delay = getattr(stat, "st_birthtime", stat.st_mtime) - end_time
    duration = end_time - start_time
    extra = config.extra_seconds_rsg
    buffer_length = ffmpeg_service.replay_duration(video_path)
    # Both bounds are measured backwards from the last frame.
    start = min(buffer_length, delay + duration + extra)
    end = max(0, delay - extra)
    if start <= end or delay >= buffer_length or delay + duration <= 0:
        raise ValueError("RSG clip is outside the replay buffer or too short for the selected trim")
    ffmpeg_service.cut_from_end(video_path, output, seconds=round(start, 6), duration=round(start - end, 6))
    signals.clip_completed.send(data=output.name)
    return output
