import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Data
from unittest import TestCase
from unittest.mock import call, patch

from draftout.clip import clip_match as clip_draftout
from ffmpeg_service import ffmpeg_service
from mcsr_enums import MatchType, TimelineType
from ranked.clip import clip_deaths, clip_match
from rsg.clip import clip_run


class ClipTests(TestCase):
    def test_stream_copy_options(self):
        with patch("ffmpeg_service.task_manager.run_process") as run:
            for duration in (None, 8):
                ffmpeg_service.cut_from_end(
                    Path("in.mkv"), Path("out.mkv"), seconds=12, duration=duration
                )
                args = run.call_args.args[0]
                self.assertEqual(
                    args[1:],
                    [
                        "-y",
                        "-sseof",
                        "-12",
                        *(["-t", "8"] if duration else []),
                        "-i",
                        "in.mkv",
                        "-map",
                        "0",
                        "-c",
                        "copy",
                        "-avoid_negative_ts",
                        "1",
                        "out.mkv",
                    ],
                )
                self.assertTrue(run.call_args.kwargs["check"])

    @patch.object(ffmpeg_service, "replay_duration", return_value=90)
    @patch.object(ffmpeg_service, "cut_from_end")
    def test_replay_bounds(self, cut, probe):
        with TemporaryDirectory() as tmp, patch(
            "ranked.clip.config", ranked_video_dir=Path(tmp), extra_seconds_ranked=0
        ):
            src = Data(suffix=".mkv", stat=lambda: Data(st_mtime=1060))
            match = Data(id_=1, type_=MatchType.RANKED_MATCH, date=950, result=Data(time=45000))
            with self.assertRaises(ValueError):
                clip_match(match, src)
            cut.assert_not_called()
            match.date = 1000
            output = clip_match(match, src)
            cut.assert_called_once_with(src, output, seconds=90, duration=30)

    @patch.object(ffmpeg_service, "replay_duration", return_value=120)
    def test_match_and_run(self, probe):
        src = Data(suffix=".mp4", stat=lambda: Data(st_mtime=1060))
        match = Data(type_=MatchType.RANKED_MATCH, result=Data(time=12999), id_=42, date=1000)
        with (
            TemporaryDirectory() as tmp,
            patch(
                "ranked.clip.config",
                ranked_video_dir=Path(tmp) / "ranked",
                extra_seconds_ranked=5,
            ),
            patch(
                "rsg.clip.config", rsg_video_dir=Path(tmp) / "rsg", extra_seconds_rsg=-3
            ),
            patch.object(ffmpeg_service, "cut_from_end") as cut,
            patch("signals.clip_completed.send") as notify,
        ):
            self.assertEqual(
                clip_match(match, src), Path(tmp) / "ranked/42/video.mp4"
            )
            self.assertEqual(
                clip_run(Data(id=17, lastUpdated=1000000, eventList=[Data(rta=40000)]), src, 1000), Path(tmp) / "rsg/17/video.mp4"
            )
            self.assertEqual(
                cut.call_args_list,
                [
                    call(src, Path(tmp) / "ranked/42/video.mp4", seconds=77.999, duration=22.999),
                    call(src, Path(tmp) / "rsg/17/video.mp4", seconds=97, duration=34),
                ],
            )
            self.assertEqual(notify.call_count, 2)

    @patch.object(ffmpeg_service, "replay_duration", return_value=120)
    def test_death_playlist_records_only_successful_player_clips(self, probe):
        src = Data(suffix=".mkv", stat=lambda: Data(st_mtime=1030))
        match = Data(
            id_=1, date=1000,
            result=Data(time=30100),
            timelines=[
                Data(uuid="other", type_=TimelineType.DEATH, time=1000),
                Data(uuid="me", type_="other", time=2000),
                Data(uuid="me", type_=TimelineType.DEATH, time=15900),
                Data(uuid="me", type_=TimelineType.DEATH, time=22000),
            ],
        )
        with (
            TemporaryDirectory() as tmp,
            patch(
                "ranked.clip.config",
                death_clip_dir=Path(tmp),
                player=Data(uuid="me"),
                death_clip_duration=10, extra_seconds_ranked=5,
                death_clip_ahead_seconds=-2,
            ),
            patch.object(
                ffmpeg_service, "cut_from_end", side_effect=[None, OSError]
            ) as cut,
            patch("signals.clip_completed.send") as notify,
        ):
            playlist = Path(tmp) / "filelist.txt"
            playlist.write_text("file 'old.mkv'\n")
            with self.assertRaises(OSError):
                clip_deaths(match, src)
            self.assertEqual(
                cut.call_args_list[0],
                call(src, Path(tmp) / "match[1]15900.mkv", seconds=57.2, duration=20),
            )
            self.assertEqual(
                playlist.read_text(), "file 'old.mkv'\nfile 'match[1]15900.mkv'\n"
            )
            self.assertFalse((Path(tmp) / "1").exists())
            notify.assert_called_once_with(data="match[1]15900.mkv")

    @patch.object(ffmpeg_service, "replay_duration", return_value=90)
    @patch.object(ffmpeg_service, "cut_from_end")
    def test_padded_draftout_and_rsg(self, cut, probe):
        src = Data(suffix=".mp4", stat=lambda: Data(st_mtime=1090, st_birthtime=1015))
        with TemporaryDirectory() as tmp, patch("signals.clip_completed.send"), patch(
            "draftout.clip.config", base_dir=Path(tmp), extra_seconds_draftout=10
        ), patch("rsg.clip.config", rsg_video_dir=Path(tmp), extra_seconds_rsg=10):
            match = Data(id=1, completedAt=1000000, durationMs=40000)
            output = clip_draftout(match, src)
            cut.assert_called_with(src, output, seconds=65, duration=60)
            run = Data(id=2, lastUpdated=990000, eventList=[Data(rta=30000)])
            output = clip_run(run, src, 1000)
            cut.assert_called_with(src, output, seconds=65, duration=60)
            match.completedAt = 1012000
            match.durationMs = 88000
            output = clip_draftout(match, src)
            cut.assert_called_with(src, output, seconds=90, duration=90)

    @patch.object(ffmpeg_service, "replay_duration", return_value=60)
    def test_missing_run_id_uses_world_uuid(self, probe):
        world = "fabb1838-38b6-4470-b905-118497e511de"
        with (
            TemporaryDirectory() as tmp,
            patch("rsg.clip.config", rsg_video_dir=Path(tmp), extra_seconds_rsg=0),
            patch.object(ffmpeg_service, "cut_from_end"),
            patch("signals.clip_completed.send"),
        ):
            src = Data(suffix=".mp4", stat=lambda: Data(st_mtime=1000))
            run = Data(id=0, worldId=world, lastUpdated=1000000, eventList=[Data(rta=30000)])
            output = clip_run(run, src, 1000)
            self.assertEqual(output.parent, Path(tmp) / world)
            self.assertTrue(output.parent.is_dir())

    def test_output_roots(self):
        from config import Config

        with TemporaryDirectory() as tmp:
            cfg = Config.model_construct(base_dir=Path(tmp))
            self.assertEqual(cfg.ranked_video_dir, Path(tmp) / "ranked")
            self.assertEqual(cfg.rsg_video_dir, Path(tmp) / "rsg")

    def test_cover_html_only_on_failure(self):
        from ranked.cover_generator import CoverGenerator

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "42"
            folder.mkdir()
            bg = folder / "bg.jpg"
            bg.write_bytes(b"test")
            cover = CoverGenerator(bg, Data(id_=42, players=[1, 2]))
            template = Path(tmp) / "template.html"
            template.write_text("test")
            with (
                patch.object(cover, "get_template_file_path", return_value=template),
                patch.object(cover, "get_render_data", return_value={}),
                patch("base.base_cover_generator.render_cover") as render,
            ):
                self.assertEqual(cover.generate(), folder / "cover.jpg")
                self.assertFalse((folder / "cover.html").exists())
                render.side_effect = RuntimeError("render failed")
                self.assertEqual(cover.generate(), bg)
                self.assertEqual((folder / "cover.html").read_text(), "test")

    def test_metadata_matches_upload(self):
        from ranked.video_info_generator import VideoInfoGenerator

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            match = Data(id_=42)
            generator = VideoInfoGenerator(match, match, None, folder / "video.mkv", None)
            with (
                patch.object(generator, "generate_video_cover", return_value=None),
                patch.object(generator, "get_video_title", return_value="测试"),
                patch.object(generator, "generate_video_desc", return_value="第一行\n第二行"),
            ):
                info = generator.generate()
            path = folder / "info.json"
            self.assertEqual(list(folder.iterdir()), [path])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {
                "title": info.video_title, "description": info.video_desc, "tags": info.video_tags,
            })
