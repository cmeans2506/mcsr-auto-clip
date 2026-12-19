from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import base64

from obs_controller import OBSController
from ranked import cover_generator
from auto_clip import AutoClip


class CoverTests(TestCase):
    def setUp(self):
        self.obs = OBSController.__new__(OBSController)
        self.obs._ws = Mock()

    @patch("obs_controller.obswebsocket.obsws")
    def test_connection_parameters(self, client):
        callback = Mock()
        for host, expected in (("localhost", "localhost"), ("::1", "[::1]"), ("[::1]", "[::1]")):
            OBSController(host, 4455, "test-password", callback)
            client.assert_called_with(expected, 4455, password="test-password", on_disconnect=callback)
        client.return_value.connect.assert_not_called()

    def test_program_scene(self):
        jpeg = b"\xff\xd8frame\xff\xd9"
        uri = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
        self.obs._ws.call.side_effect = [
            SimpleNamespace(datain={"currentProgramSceneName": "游戏"}),
            SimpleNamespace(datain={"imageData": uri}),
        ]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "底图.jpg"
            self.assertEqual(self.obs.capture_cover(path), path)
            self.assertEqual(path.read_bytes(), jpeg)
        scene, image = [c.args[0] for c in self.obs._ws.call.call_args_list]
        self.assertEqual(scene.name, "GetCurrentProgramScene")
        self.assertEqual(image.name, "GetSourceScreenshot")
        self.assertEqual(image.data()["sourceName"], "游戏")
        self.assertEqual(image.data()["imageFormat"], "jpg")

    def test_missing_or_corrupt_frame(self):
        scene = SimpleNamespace(datain={"sceneName": "game"})
        self.obs._ws.call.side_effect = [
            TimeoutError(),
            scene,
            SimpleNamespace(datain={"imageData": "YWJj"}),
        ]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "bg.jpg"
            self.assertIsNone(self.obs.capture_cover(path))
            self.assertIsNone(self.obs.capture_cover(path))
            self.assertFalse(path.exists())

    def test_cover_write_failure(self):
        self.obs._ws.call.side_effect = [
            SimpleNamespace(datain={"sceneName": "game"}),
            SimpleNamespace(datain={"imageData": base64.b64encode(b"\xff\xd8frame\xff\xd9").decode()}),
        ]
        with patch.object(Path, "write_bytes", side_effect=OSError("disk full")) as write:
            self.assertIsNone(self.obs.capture_cover(Path("bg.jpg")))
            write.assert_called_once()

    def test_cover_flow_for_both_modes(self):
        from ranked.video_info_generator import VideoInfoGenerator as Ranked
        from rsg.video_info_generator import VideoInfoGenerator as Rsg

        with TemporaryDirectory() as tmp, patch("base.base_video_info_generator.config") as settings:
            video = Path(tmp) / "clip.mp4"
            match = SimpleNamespace(id_=123)
            for mode, info in (
                ("ranked", Ranked(match, match, Mock(), video, self.obs)),
                ("rsg", Rsg(SimpleNamespace(id=123), video, Mock(), self.obs)),
            ):
                with self.subTest(mode=mode), patch.object(self.obs, "capture_cover") as capture, patch(
                    f"{mode}.video_info_generator.CoverGenerator"
                ) as factory:
                    settings.use_cover = False
                    self.assertIsNone(info.generate_video_cover())
                    capture.assert_not_called()
                    settings.use_cover = True
                    capture.return_value = None
                    self.assertIsNone(info.generate_video_cover())
                    path = video.with_name("bg.jpg")
                    capture.assert_called_once_with(path)
                    factory.assert_not_called()
                    path.write_bytes(b"frame")
                    capture.return_value = path

                    def create(bg_path, **kwargs):
                        self.assertEqual(bg_path, video.with_name("bg.jpg"))
                        self.assertEqual(bg_path.read_bytes(), b"frame")
                        return Mock(generate=Mock(return_value=bg_path))

                    factory.side_effect = create
                    self.assertEqual(info.generate_video_cover(), video.with_name("bg.jpg"))
                    factory.assert_called_once()

    def test_direct_cover_and_render_fallback(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            settings = SimpleNamespace(
                ranked_video_dir=folder,
                template_dir=cover_generator.config.template_dir,
            )
            match = SimpleNamespace(id_=123, players=[])
            with patch.object(cover_generator, "config", settings):
                bg_path = folder / "custom.jpg"
                with self.assertRaises(FileNotFoundError):
                    cover_generator.CoverGenerator(bg_path, match)
                bg_path.touch()
                with self.assertRaises(ValueError):
                    cover_generator.CoverGenerator(bg_path, match)
                bg_path.write_bytes(b"first")
                gen = cover_generator.CoverGenerator(bg_path=bg_path, match_info=match)
                self.assertEqual(gen.generate(), bg_path)
                match.players = [1, 2]
                with (
                    patch.object(
                        gen,
                        "get_render_data",
                        return_value={"left_player": {}, "right_player": {}},
                    ),
                    patch.object(gen, "capture_screenshot", return_value=None),
                ):
                    self.assertEqual(gen.generate(), bg_path)
                    self.assertEqual(bg_path.read_bytes(), b"first")

    def test_ranked_passes_obs_to_generator(self):
        clip = AutoClip.__new__(AutoClip)
        clip.obs_controller = Mock()
        clip.ranked_service = Mock()
        match = SimpleNamespace(id_=1, is_valid_for_upload=False)
        with patch("auto_clip.clip_match"), patch("auto_clip.RankedVideoInfoGenerator") as gen:
            clip.ranked_any(match, Path("test.mkv"))
            self.assertIs(gen.call_args.kwargs["obs_controller"], clip.obs_controller)
            clip.obs_controller.capture_cover.assert_not_called()
            gen.return_value.generate.assert_called_once_with()
