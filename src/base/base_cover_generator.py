import base64
from abc import ABC, abstractmethod
from functools import cache
from typing import Optional

from base.browser_screenshot import render_cover
from jinja2 import Template
from pathlib import Path
import mimetypes

mimetypes.add_type("font/ttf", ".ttf")
mimetypes.add_type("font/otf", ".otf")
mimetypes.add_type("font/woff", ".woff")
mimetypes.add_type("font/woff2", ".woff2")

from ffmpeg_service import ffmpeg_service
from logger import setup_logger

logger = setup_logger(__name__)


class BaseCoverGenerator(ABC):
    def __init__(self, video_path: Path):
        self.video_path = video_path


    @staticmethod
    @cache
    def get_base64(resource_path: Path):
       mime_type, _ = mimetypes.guess_type(resource_path)
       if not mime_type:
           mime_type = "application/octet-stream"

       try:
           with open(resource_path, "rb") as resource_file:
               encoded = base64.b64encode(resource_file.read()).decode("utf-8")
               return f"data:{mime_type};base64,{encoded}"
       except Exception as e:
           logger.warning(f"Failed to read {resource_path}, error: {e}")
           return ""


    @staticmethod
    def capture_screenshot(html_content: str, output_path: Path) -> Optional[Path]:
        """
        根据 html 字符串生成图片
        :param html_content: html 字符串
        :param output_path: 图片
        :return: 生成成功的时候返回生成图片的路径，生成错误的时候返回 None
        """
        try:
            render_cover(html_content, output_path)
            logger.info(f"Cover generated at: {output_path}")
            return output_path
        except Exception as e:
            logger.warning(f"Error generating cover: {e}")
            return None

    @abstractmethod
    def get_template_file_path(self) -> Path:
        pass

    def should_render_html(self) -> bool:
        return True

    @abstractmethod
    def get_bg_path(self) -> Path:
        pass

    @abstractmethod
    def get_render_data(self) -> dict[str, str]:
        pass

    @abstractmethod
    def get_save_path(self) -> Path:
        pass

    @abstractmethod
    def get_html_path(self) -> Path:
        pass


    def generate(self) -> Path:
        template = Template(self.get_template_file_path().read_text(encoding='utf8'))

        bg_path = self.get_bg_path()
        ffmpeg_service.screenshot(video_path=self.video_path, ss=120, output_path=bg_path)

        if not self.should_render_html():
            return bg_path

        html_content = template.render(**self.get_render_data())

        html_path = self.get_html_path()
        html_path.write_text(html_content, encoding="utf-8")
        logger.debug(f"Cover HTML written to: {html_path}")

        ret = self.capture_screenshot(html_content, self.get_save_path())
        if ret is None:
            logger.warning(f"Error generating cover; falling back to: {bg_path}")
            return bg_path

        return ret