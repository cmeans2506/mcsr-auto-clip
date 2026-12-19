import json
from pathlib import Path
from abc import ABC, abstractmethod
from typing import Optional

from base.base_cover_generator import BaseCoverGenerator
from config import config
from obs_controller import OBSController
from bilibili_uploader import UploadInfo, VideoType

from logger import setup_logger

logger = setup_logger(__name__)


class BaseVideoInfoGenerator(ABC):
    def __init__(self, video_path: Path, obs_controller: OBSController):
        self.video_path = video_path
        self.obs_controller = obs_controller

    @abstractmethod
    def get_video_title(self) -> str:
        pass

    @abstractmethod
    def get_video_id(self) -> int:
        pass

    @abstractmethod
    def get_video_type(self) -> VideoType:
        pass

    @abstractmethod
    def _create_cover_generator(self, bg_path: Path) -> BaseCoverGenerator:
        pass

    def generate_video_cover(self) -> Optional[Path]:
        if not config.use_cover:
            return None

        save_path = self.video_path.with_name("bg.jpg")
        bg_path = self.obs_controller.capture_cover(save_path)
        if bg_path is None:
            return None

        return self._create_cover_generator(bg_path).generate()

    @abstractmethod
    def generate_video_desc(self) -> str:
        pass

    @abstractmethod
    def generate_video_tags(self) -> list[str]:
        pass

    def generate(self) -> UploadInfo:
        info = UploadInfo(
            id=self.get_video_id(),
            type=self.get_video_type(),
            cover_path=self.generate_video_cover(),
            video_title=self.get_video_title(),
            video_desc=self.generate_video_desc(),
            video_tags=self.generate_video_tags(),
            video_path=self.video_path,
        )
        metadata = {
            "title": info.video_title,
            "description": info.video_desc,
            "tags": info.video_tags,
        }
        path = self.video_path.with_name("info.json")
        path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.debug("Video metadata written to %s", path)
        return info
