import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from auto_clip import AutoClip, config, ffmpeg_service


class RankedJobTests(unittest.TestCase):
    def test_death_clip_without_full_match_clip(self):
        job = AutoClip.__new__(AutoClip)
        match_data = SimpleNamespace(id_=123)
        replay_path = Path("replay.mkv")
        job.ranked_service = Mock()
        job.ranked_service.get_latest_match.return_value = None
        job.ranked_service.get_latest_death_match.return_value = match_data
        job.obs_controller = Mock()
        job.obs_controller.save_replay.return_value = replay_path
        job.ranked_any = Mock()

        with patch.object(config, "clean_raw_file", False), patch.object(
            ffmpeg_service, "death_clip"
        ) as death_clip:
            job._ranked_job()

        job.obs_controller.save_replay.assert_called_once_with()
        death_clip.assert_called_once_with(match_data=match_data, video_path=replay_path)
        job.ranked_any.assert_not_called()
