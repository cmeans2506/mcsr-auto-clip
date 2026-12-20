from pathlib import Path

import signals
from config import config
from ffmpeg_service import ffmpeg_service
from logger import setup_logger
from mcsr_enums import MatchType, TimelineType
from ranked.ranked_service import MatchData, MatchInfo

logger = setup_logger(__name__)


def clip_match(match_info: MatchInfo, video_path: Path) -> Path:
    if match_info.type_ == MatchType.PRIVATE_ROOM_MATCH:
        logger.warning(
            "Private room match detected. Clips might be inaccurate "
            "if 'Match ends with completions' is not set to 0!"
        )

    directory = config.ranked_video_dir / str(match_info.id_)
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / f"video{video_path.suffix}"
    stat = video_path.stat()
    delay = getattr(stat, "st_birthtime", stat.st_mtime) - match_info.date
    duration = match_info.result.time / 1000
    extra = config.extra_seconds_ranked
    buffer_length = ffmpeg_service.replay_duration(video_path)
    # Both bounds are measured backwards from the last frame.
    start = min(buffer_length, delay + duration + extra)
    end = max(0, delay - extra)
    if start <= end or delay >= buffer_length or delay + duration <= 0:
        raise ValueError("Match is outside the OBS replay buffer")
    ffmpeg_service.cut_from_end(video_path, output, seconds=round(start, 6), duration=round(start - end, 6))
    signals.clip_completed.send(data=output.name)
    return output


def death_clip_events(match_data: MatchData):
    for event in match_data.timelines:
        if event.type_ == TimelineType.DEATH and event.uuid == config.player.uuid:
            yield event, match_data.date - (match_data.result.time - event.time) / 1000 - config.death_clip_ahead_seconds


def clip_deaths(match_data: MatchData, video_path: Path) -> list[Path]:
    directory = config.death_clip_dir
    duration = config.death_clip_duration
    buffer_length = ffmpeg_service.replay_duration(video_path)
    outputs = []
    stat = video_path.stat()
    saved_at = getattr(stat, "st_birthtime", stat.st_mtime)
    for event, end_time in death_clip_events(match_data):
        end_offset = saved_at - end_time
        output = directory / f"match[{match_data.id_}]{event.time}{video_path.suffix}"
        extra = config.extra_seconds_ranked
        # Both bounds are measured backwards from the last frame.
        start = min(buffer_length, end_offset + duration + extra)
        end = max(0, end_offset - extra)
        if start <= end or end_offset >= buffer_length or end_offset + duration <= 0:
            continue
        ffmpeg_service.cut_from_end(video_path, output, seconds=round(start, 6), duration=round(start - end, 6))
        with (directory / "filelist.txt").open("a", encoding="utf-8") as playlist:
            playlist.write(f"file '{output.name}'\n")
        outputs.append(output)
        signals.clip_completed.send(data=output.name)

    return outputs
