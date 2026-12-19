from pathlib import Path
from uuid import UUID, uuid4

import signals
from config import config
from ffmpeg_service import ffmpeg_service
from rsg.paceman_service import LiveRunData


def clip_run(live_run: LiveRunData, video_path: Path) -> Path:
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
    seconds = live_run.rta + config.extra_seconds_rsg
    ffmpeg_service.cut_from_end(video_path, output, seconds=seconds)
    signals.clip_completed.send(data=output.name)
    return output
