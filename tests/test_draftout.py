from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import UUID

from pydantic import ValidationError

from auto_clip import AutoClip
from config import Config, DraftoutRule, config
from draftout.description_generator import DescriptionGenerator
from draftout.draftout_service import DraftoutService, MatchInfo


ME = UUID(int=1)
OTHER = UUID(int=2)


class DraftoutTests(TestCase):
    def setUp(self):
        self.settings = Config(launch_time=100)
        for key in ("clip_setting", "upload_setting", "launch_time", "player"):
            self.enterContext(patch.object(config, key, getattr(self.settings, key)))
        self.match = dict(id=10, matchType="quick_play", gameMode="draftout", completedAt=100001,
                          outcome="finished", durationMs=60000, participants=[
                              dict(username="Other", uuid=str(OTHER), won=False, score=1),
                              dict(username="Mine", uuid=str(ME), won=True, score=2)])
        self.details = dict(self.match, seed="42", goals=[
            dict(index=3, id="LAST", completed=False),
            dict(index=1, id="SECOND", completed=True, completedByUuid=str(ME), completedAtMs=2000),
            dict(index=0, id="FIRST", data="red", completed=True, completedByUuid=str(OTHER), completedAtMs=2000),
            dict(index=2, id="THIRD", completed=True, completedByUuid=str(ME), completedAtMs=0)])
        self.service = DraftoutService()
        self.service._get = Mock(side_effect=self.response)

    def response(self, path, **params):
        if "filter" not in params:
            self.assertEqual(path, f"{config.player.name}/10")
            return {"match": self.details}
        if params["filter"] == "quick-play":
            return {"player": {"uuid": str(ME)}, "matches": [self.match]}
        return {"player": None}

    def test_rules(self):
        rule = DraftoutRule(min_score=2)
        info = MatchInfo(**self.match)
        self.assertTrue(info.qualifies(rule, ME))
        self.assertFalse(info.qualifies(rule, OTHER))
        rule.require_win = False
        self.assertFalse(info.qualifies(rule, OTHER))
        rule.min_score = 1
        self.assertTrue(info.qualifies(rule, OTHER))
        info.outcome = "forfeited"
        self.assertFalse(info.qualifies(rule, ME))
        rule.allow_forfeit = True
        self.assertTrue(info.qualifies(rule, ME))
        for outcome in ("draw", "draw_by_vote", "cancelled", "unknown"):
            info.outcome = outcome
            self.assertFalse(info.qualifies(rule, ME))

    def test_settings(self):
        def change(n):
            return self.settings.edited({"upload_setting": {"draftout": {"lobby": {"min_score": n}}}})

        edited = change(5)
        self.assertEqual(edited.upload_setting.draftout.lobby.min_score, 5)
        self.assertEqual(edited.clip_setting.draftout.lobby.min_score, 0)
        self.assertEqual(edited.upload_setting.draftout.competitive.min_score, 0)
        with self.assertRaises(ValidationError):
            change(-1)

    def test_skip_before_details(self):
        for field, value in (("gameMode", "lockout"), ("gameMode", "blackout"), ("completedAt", 99999),
                             ("outcome", "forfeited")):
            with patch.dict(self.match, {field: value}):
                self.assertIsNone(self.service.get_latest_match())
        self.service.processed.add(10)
        self.assertIsNone(self.service.get_latest_match())
        self.assertTrue(all("filter" in call.kwargs for call in self.service._get.call_args_list))

    def test_details_and_timeline(self):
        match = self.service.get_latest_match()
        self.assertTrue(match.is_valid_for_upload)
        config.upload_setting.draftout.quick_play.min_score = 3
        self.assertFalse(match.is_valid_for_upload)
        desc = DescriptionGenerator(match, Path("video.mp4")).generate_sub_template()
        self.assertIn("1. First (red)\n2. Second\n3. Third\n4. Last", desc)
        self.assertIn("00:00 Mine #3 Third  1:0\n00:02 Other #1 First (red)  1:1\n00:02 Mine #2 Second  2:1", desc)
        self.details["gameMode"] = "blackout"
        self.assertIsNone(self.service.get_latest_match())

    def test_long_board_preserves_events(self):
        self.details["goals"] = [
            dict(index=i, id="OBTAIN_64_COLORED_CONCRETE", data="orange", completed=True,
                 completedByUuid=str(ME), completedAtMs=i * 1000) for i in range(25)]
        self.details["participants"][0]["score"] = 0
        self.details["participants"][1]["score"] = 25
        match = self.service.get_latest_match()
        desc = DescriptionGenerator(match, Path("video.mp4")).generate_sub_template()
        self.assertEqual(desc.count("Obtain 64 colored concrete (orange)"), 25)
        self.assertEqual(desc.count("Mine #"), 25)
        self.assertIn("00:24 Mine #25  25:0", desc)

    def test_job_upload_once(self):
        job = AutoClip.__new__(AutoClip)
        job.draftout_service = self.service
        job.obs_controller = Mock()
        with patch.object(config, "use_upload", True), patch("auto_clip.clip_draftout"), \
                patch("auto_clip.DraftoutVideoInfoGenerator"), patch("auto_clip.bili_uploader.upload") as upload:
            job._draftout_job()
            job._draftout_job()
            upload.assert_called_once()
            job.obs_controller.save_replay.assert_called_once()
