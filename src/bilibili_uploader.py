from pydantic import BaseModel, Field
import json
from pathlib import Path
from datetime import datetime
import threading
from concurrent.futures import Future
from typing import Optional, Literal
from dataclasses import dataclass

import signals
from task_manager import task_manager
import util
from config import config
from logger import setup_logger
from my_exceptions import BiliupNotConfiguredException, BiliupUploadError



logger = setup_logger(__name__)

VideoType = Literal["RANKED", "RSG", "DRAFTOUT"]

@dataclass
class UploadInfo:
    id: int
    type: VideoType
    cover_path: Optional[Path]
    video_title: str
    video_desc: str
    video_tags: list[str]
    video_path: Path


def load_extension():
    try:
        import mcsr_uploader
    except ImportError as exc:
        raise BiliupNotConfiguredException() from exc
    return mcsr_uploader


class BiliUploader:

    class UploadHistoryInfo(BaseModel):
        id_: int = Field(alias='id')
        type_: str = Field(alias='type')
        aid: str
        bvid: str
        title: str
        upload_time: str

    def __init__(self, directory=None):
        self._lock = threading.Lock()
        directory = directory or config.base_dir
        self.reload(directory, self.read_history(directory))

    @classmethod
    def read_history(cls, directory: Path):
        path = directory / "up_history.json"
        if not path.exists():
            return []
        with path.open(encoding="utf8") as source:
            entries = json.load(source)
        if not isinstance(entries, list):
            raise ValueError("Invalid upload history")
        return [cls.UploadHistoryInfo.model_validate(entry) for entry in entries]

    def reload(self, directory: Path, history: list[UploadHistoryInfo]):
        with self._lock:
            self._up_history_path = directory / "up_history.json"
            self._upload_history_list = history

    def _write_back(self):
        with open(self._up_history_path, "w", encoding="utf8") as up_history_file:
            history_data = [item.model_dump(by_alias=True) for item in self._upload_history_list]
            json.dump(history_data, up_history_file, indent=4, ensure_ascii=False)
        logger.info("Upload history has been written to file.")


    def _upload_task(self, video_info: UploadInfo):
        logger.info(f"Uploading: {video_info.video_title}")
        uploader = load_extension()
        try:
            aid, bvid = uploader.upload(
                cookies=config.base_dir / "cookies.json",
                video=video_info.video_path,
                title=video_info.video_title,
                desc=video_info.video_desc,
                tag=",".join(video_info.video_tags),
                cover=video_info.cover_path if config.use_cover else None,
            )
        except Exception as exc:
            raise BiliupUploadError(str(exc)) from exc
        logger.info(f"Video '{video_info.video_title}' successfully uploaded to {bvid}")

        with self._lock:
            self._upload_history_list.append(
                BiliUploader.UploadHistoryInfo(
                    id=video_info.id,
                    type=video_info.type,
                    aid=aid,
                    bvid=bvid,
                    title=video_info.video_title,
                    upload_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )
            )
            self._write_back()
        signals.upload_completed.send(data=f"{video_info.video_title} | {bvid}")

        return bvid

    def history(self):
        with self._lock:
            return [item.model_dump(by_alias=True) for item in reversed(self._upload_history_list)]

    def _upload_worker(self, info, result):
        with task_manager.track_task("upload"):
            try:
                result.set_result(self._upload_task(info))
            except Exception:
                result.set_result(None)
                logger.exception("Upload failed")
                signals.upload_failed.send(data=str(info.video_title))


    def upload(self, video_info: UploadInfo):
        result = Future()
        thread = threading.Thread(
            target=self._upload_worker,
            args=(video_info, result),
            name=f"Upload-{video_info.video_title}",
            daemon=True
        )
        thread.start()
        return result

    def get_upload_history_by_id(self, id_: int) -> Optional[UploadHistoryInfo]:
        with self._lock:
            return util.find_first(lambda u: u.id_ == id_, self._upload_history_list)

    def get_latest_upload_history(self) -> Optional[UploadHistoryInfo]:
        with self._lock:
            return self._upload_history_list[-1] if self._upload_history_list else None


bili_uploader = BiliUploader()
