from unittest import TestCase

from pydantic import ValidationError

from config import Config


class ConfigTests(TestCase):
    def test_input_ranges(self):
        ranges = Config.input_ranges()
        self.assertEqual(ranges, {
            "port": (1, 65535),
            "extra_seconds_ranked": (0, 60),
            "extra_seconds_draftout": (0, 60),
            "extra_seconds_rsg": (-30, 30),
            "wait_for_datapack": (0, 60),
            "death_clip_duration": (1, 120),
            "death_clip_ahead_seconds": (-20, 20),
        })
        for key, (low, high) in ranges.items():
            for value in (low, high):
                self.assertEqual(getattr(Config(**{key: value}), key), value)
            for value in (low - 1, high + 1):
                with self.assertRaises(ValidationError):
                    Config(**{key: value})

    def test_model_validation(self):
        for host in ("localhost", "obs-pc.local", "127.0.0.1", "::1"):
            self.assertEqual(Config(host=host).host, host)
        for patch in ({"host": "256.0.0.1"}, {"host": "invalid/path"},
                      {"player": {"name": "bad name", "uuid": "test"}}):
            with self.assertRaises(ValidationError):
                Config(**patch)
        for section in ("clip_setting", "upload_setting"):
            for patch in ({"ranked": {"RANKED_MATCH": {"max_time": 3600000}}},
                          {"rsg": {"rsg.credits": -1}}):
                with self.assertRaises(ValidationError):
                    Config().edited({section: patch})

    def test_nested_patch_and_read_only_fields(self):
        original = Config(password="test")
        patch = {"player": {"name": "Player_1"},
                 "clip_setting": {"ranked": {"RANKED_MATCH": {"max_time": 1}}}}
        changed = original.edited(patch)
        self.assertEqual(changed.player.uuid, original.player.uuid)
        self.assertEqual(changed.player.name, "Player_1")
        match = changed.clip_setting.ranked["RANKED_MATCH"]
        self.assertEqual(match.max_time, 1)
        self.assertEqual(match.seed_type, original.clip_setting.ranked["RANKED_MATCH"].seed_type)
        self.assertNotEqual(original.clip_setting.ranked["RANKED_MATCH"].max_time, 1)
        self.assertNotIn("password", changed.public_config())
        self.assertTrue(changed.public_config()["password_set"])
        for bad in ({"port": "4455"}, {"use_upload": 1}, {"player": {"uuid": "x"}},
                    {"working_dir": "x"}, {"player": {}}, {"launch_time": 1}):
            with self.assertRaises(ValueError):
                original.edited(bad)

    def test_section_defaults(self):
        for section in ("time", "system"):
            patch = Config.section_defaults(section)
            self.assertNotIn("password", patch)
            self.assertFalse(Config.launch_fields.intersection(patch))
            self.assertEqual(Config().edited(patch).model_dump(), Config().model_dump())
