import json
import threading
import time
from concurrent.futures import Future

from pydantic import BaseModel, Field

import signals
import util
from config import config_dir
from logger import setup_logger
from rsg.paceman_service import Event, EventIdType, LiveRunData

logger = setup_logger(__name__)


IGT_LIMIT_MS = 3_600_000
RSG_PB_EVENT_ID = frozenset({"rsg.first_portal", "rsg.enter_stronghold", "rsg.enter_end", "rsg.credits"})


class Record(BaseModel, validate_assignment=True):
    id: int = 0
    igt: int = Field(default=0, ge=0, lt=3_600_000)
    bvid: str | None = Field(default=None, pattern=r"^BV[A-Za-z0-9]{10}$")
    time: int = Field(default=0, ge=0, le=253402300799)

    def edited(self, **changes) -> "Record":
        if "id" in changes:
            raise ValueError("Cannot modify ID")
        if changes.get("igt") and not self.time:
            changes.setdefault("time", int(time.time()))
        item = Record.model_validate(self.model_dump() | changes, strict=True, extra="forbid")
        if item.bvid and not item.igt:
            raise ValueError("IGT")
        return item


class RsgPb:
    def __init__(self):
        self.lock = threading.RLock()
        self.pb_info: dict[EventIdType, Record] = {
            EventIdType.FIRST_PORTAL: Record(),
            EventIdType.ENTER_STRONGHOLD: Record(),
            EventIdType.ENTER_END: Record(),
            EventIdType.FINISH: Record()
        }
        self.pb_file_path = config_dir / "pb.json"
        if self.pb_file_path.exists():
            with open(self.pb_file_path, "r", encoding="utf8") as pb_file:
                raw_data = json.load(pb_file)

                for event_id, record_data in raw_data.items():
                    if event_id in RSG_PB_EVENT_ID:
                        self.pb_info[event_id] = Record(**record_data)

                loaded_keys = set(raw_data.keys())
                if loaded_keys != RSG_PB_EVENT_ID:
                    missing = RSG_PB_EVENT_ID - loaded_keys
                    extra = loaded_keys - RSG_PB_EVENT_ID
                    if missing:
                        logger.warning(f"pb.json: Missing keys: {missing}. Filling with default values.")
                    if extra:
                        logger.warning(f"pb.json: Extra keys found: {extra}.")

    def is_pb(self, event: Event) -> bool:
        if self.pb_info.get(event.eventId) is None:
            return False

        return 0 < event.igt < IGT_LIMIT_MS and (not self.pb_info[event.eventId].igt or event.igt < self.pb_info[event.eventId].igt)

    def _save(self, records: dict[EventIdType, Record]):
        temp = self.pb_file_path.with_suffix(".tmp")
        with temp.open("w", encoding="utf8") as pb_file:
            json.dump({key: item.model_dump() for key, item in records.items()}, pb_file, indent=4)
        temp.replace(self.pb_file_path)
        self.pb_info = records

    def update_record(self, key: EventIdType, **changes):
        with self.lock:
            record = self.pb_info[key].edited(**changes)
            self._save({**self.pb_info, key: record})
        signals.pb_updated.send()

    def reset_records(self):
        with self.lock:
            self._save({key: Record() for key in self.pb_info})
        signals.pb_updated.send()

    def check_for_pb(self, live_run: LiveRunData, upload: Future | None = None):
        updated = {}
        with self.lock:
            now = int(time.time())
            for event in live_run.eventList:
                if self.is_pb(event):
                    record = Record(id=live_run.id, igt=event.igt, time=now)
                    self.pb_info[event.eventId] = record
                    updated[event.eventId] = record

            if not updated:
                logger.info("Live run %s is not PB for any events.", live_run.id)
                return
            self._save(self.pb_info)

        signals.pb_updated.send(data=", ".join(map(str, updated)))
        if upload is None:
            return

        def on_uploaded(future: Future):
            if future.cancelled():
                return
            try:
                bvid = future.result()
            except Exception:
                logger.exception("Failed to obtain the PB video ID")
                return
            if not bvid:
                return

            with self.lock:
                # Only mutate records created by this run, even if a newer PB replaced them.
                for record in updated.values():
                    record.bvid = bvid
                self._save(self.pb_info)

        upload.add_done_callback(on_uploaded)

    def get_records(self) -> dict[EventIdType, dict[str, int | str | None]]:
        with self.lock:
            return {key: record.model_dump() for key, record in self.pb_info.items()}

    def get_pb_summary(self):
        """获取PB摘要信息(用于显示)"""
        summary = []

        for event_id, record in self.pb_info:
            if record.bvid and record.igt > 0:
                igt_str = util.ts_to_str(record.igt)
                timestamp = record.time
                date_str = f"{timestamp:%Y-%m-%d}" if timestamp > 0 else "unknown date"

                summary.append(f"{event_id}: {igt_str} - {record.bvid} ({date_str})")

        return ', '.join(summary) if summary else "No pb records"


# rsg_pb = RsgPb() if config.use_rsg_pb else None
