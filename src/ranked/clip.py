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
    # OBS creates the replay file when saving, before the buffer finishes writing.
    stat = video_path.stat()
    delay = max(0, getattr(stat, "st_birthtime", stat.st_mtime) - match_info.date)
    duration = match_info.result.time / 1000 + config.extra_seconds_ranked
    seconds = min(delay + duration, ffmpeg_service.replay_duration(video_path))
    if seconds <= delay:
        raise ValueError("Match is outside the OBS replay buffer")
    ffmpeg_service.cut_from_end(video_path, output, seconds=round(seconds, 6),
                                duration=round(seconds - delay, 6))
    signals.clip_completed.send(data=output.name)
    return output


def clip_deaths(match_data: MatchData, video_path: Path) -> list[Path]:
    directory = config.death_clip_dir
    duration = config.death_clip_duration
    ahead = config.death_clip_ahead_seconds
    player = config.player.uuid
    stat = video_path.stat()
    delay = max(0, getattr(stat, "st_birthtime", stat.st_mtime) - match_data.date)
    buffer_length = ffmpeg_service.replay_duration(video_path)
    outputs = []
    for event in match_data.timelines:
        if event.type_ != TimelineType.DEATH or event.uuid != player:
            continue

        end_offset = delay + (match_data.result.time - event.time) / 1000 + ahead
        seconds = min(buffer_length, end_offset + duration)
        length = seconds - max(0, end_offset)
        if length <= 0:
            continue
        output = directory / f"match[{match_data.id_}]{event.time}{video_path.suffix}"
        ffmpeg_service.cut_from_end(video_path, output, seconds=round(seconds, 6),
                                    duration=round(length, 6))
        with (directory / "filelist.txt").open("a", encoding="utf-8") as playlist:
            playlist.write(f"file '{output.name}'\n")
        outputs.append(output)
        signals.clip_completed.send(data=output.name)

    return outputs
