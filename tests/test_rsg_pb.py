from concurrent.futures import Future
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from rsg.description_generator import DescriptionGenerator
from rsg.rsg_pb import EventIdType, Record, RsgPb


class PbTests(TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("rsg.rsg_pb.config_dir", folder))
        self.notify = self.enterContext(patch("signals.pb_updated.send"))
        self.pb = RsgPb()
        self.finish = EventIdType.FINISH
        self.run_data = SimpleNamespace(id=0, eventList=[
            SimpleNamespace(eventId=self.finish, igt=570000),
            SimpleNamespace(eventId=EventIdType.ENTER_END, igt=500000),
        ])

    def test_record_validation(self):
        record = Record(id=42, igt=12000)
        edited = record.edited(bvid="BV1234567890")
        self.assertEqual(edited.id, 42)
        self.assertIsNone(record.bvid)
        for invalid in ({"igt": 3600000}, {"time": -1}, {"bvid": "invalid"}):
            with self.assertRaises(ValueError):
                Record(**invalid)
            with self.assertRaises(ValueError):
                record.edited(**invalid)
        with self.assertRaises(ValueError):
            record.bvid = "invalid"
        self.run_data.eventList[0].igt = 3600000
        self.assertFalse(self.pb.is_pb(self.run_data.eventList[0]))

    def test_manual_update_and_reset_during_upload(self):
        upload = Future()
        self.pb.check_for_pb(self.run_data, upload)
        self.pb.update_record(self.finish, bvid="BV1234567890")
        upload.set_result("BVold1234567")
        self.assertEqual(RsgPb().pb_info[self.finish].bvid, "BV1234567890")
        self.assertEqual(RsgPb().pb_info[EventIdType.ENTER_END].bvid, "BVold1234567")
        self.pb.reset_records()
        self.assertTrue(all(not item.igt for item in RsgPb().pb_info.values()))

    def test_unsaved_edits_do_not_change_records(self):
        before = self.pb.get_records()
        for changes in ({"igt": True}, {"igt": 3600000}, {"id": 1}, {"bvid": "BV1234567890"}):
            with self.assertRaises(ValueError):
                self.pb.update_record(self.finish, **changes)
        with patch.object(Path, "replace", side_effect=OSError), self.assertRaises(OSError):
            self.pb.update_record(self.finish, igt=12000)
        self.assertEqual(self.pb.get_records(), before)
        self.notify.assert_not_called()

    def test_pending_then_uploaded(self):
        upload = Future()
        self.pb.check_for_pb(self.run_data, upload)
        saved = RsgPb().pb_info[self.finish]
        self.assertEqual(saved.igt, 570000)
        self.assertIsNone(saved.bvid)
        desc = DescriptionGenerator(self.run_data, Path("video.mp4"), self.pb)
        with patch("rsg.description_generator.config", use_rsg_pb=True):
            self.assertNotIn("link:", desc._generate_pb_info())
            upload.set_result("BV1234567890")
            self.assertIn("link: BV1234567890", desc._generate_pb_info())
        for event in self.run_data.eventList:
            self.assertEqual(RsgPb().pb_info[event.eventId].bvid, "BV1234567890")
        self.notify.assert_called_once()

    def test_finished_upload_and_replaced_record(self):
        old, new = Future(), Future()
        self.pb.check_for_pb(self.run_data, old)
        self.run_data.eventList[0].igt = 540000
        new.set_result("BVnew1234567")
        self.pb.check_for_pb(self.run_data, new)
        old.set_result("BVold1234567")
        saved = RsgPb().pb_info
        self.assertEqual(saved[self.finish].bvid, "BVnew1234567")
        self.assertEqual(saved[EventIdType.ENTER_END].bvid, "BVold1234567")

    def test_no_upload_failure_and_cancellation(self):
        failed, cancelled = Future(), Future()
        failed.set_result(None)
        cancelled.cancel()
        for upload in (None, failed, cancelled):
            self.run_data.eventList[0].igt -= 1000
            self.pb.check_for_pb(self.run_data, upload)
            saved = RsgPb().pb_info[self.finish]
            self.assertEqual(saved.igt, self.run_data.eventList[0].igt)
            self.assertIsNone(saved.bvid)
        self.pb.check_for_pb(self.run_data)
        self.assertEqual(self.notify.call_count, 3)
