import json
import shutil
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from config import config
from logger import setup_logger
from my_exceptions import FfmpegNotConfiguredException
from task_manager import task_manager

logger = setup_logger(__name__)


class FfmpegService:
    FFMPEG_PATH = config.assets_dir / "ffmpeg" / "bin" / "ffmpeg.exe"
    FFPROBE_PATH = config.assets_dir / "ffmpeg" / "bin" / "ffprobe.exe"

    @dataclass
    class VideoInfo:
        width: int
        height: int
        size: int       # MB
        bit_rate: int   # kbps
        frame_rate: int
        codec_name: str


    @staticmethod
    def check():
        if shutil.which(FfmpegService.FFPROBE_PATH) is None or shutil.which(FfmpegService.FFMPEG_PATH) is None:
            raise FfmpegNotConfiguredException()

        logger.info("ffmpeg check passed!")


    @staticmethod
    def get_video_info(file_path: Path) -> VideoInfo:
        logger.debug(f"Retrieving info for video: {file_path}")
        command = [
            str(FfmpegService.FFPROBE_PATH),
            "-v", "error",  # 只输出错误信息
            "-select_streams", "v:0",  # 只选择第一个视频流
            "-show_entries", "stream=width,height,r_frame_rate,bit_rate,duration,codec_name",  # 选择需要的字段
            "-show_format",  # 获取文件格式信息
            "-print_format", "json",
            str(file_path)
        ]
        logger.debug(f"Running command: {' '.join(command)}")
        result = task_manager.run_process(command, check=True, stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
        logger.debug(f"ffprobe stdout: {result.stdout}")
        video_info = json.loads(result.stdout)
        # 提取相关信息
        stream = video_info["streams"][0]
        format_info = video_info["format"]

        # 在网络传输和多媒体领域，标准做法是使用 10 进制
        # 而在存储和内存领域，标准做法是使用 2 进制
        return FfmpegService.VideoInfo(
            width=stream["width"],
            height=stream["height"],
            size=file_path.stat().st_size // (1024 * 1024),
            bit_rate=int(format_info["bit_rate"]) // 1000,
            frame_rate=int(Fraction(stream["r_frame_rate"])),
            codec_name=stream["codec_name"]
        )


    @staticmethod
    def replay_duration(path: Path) -> float:
        result = task_manager.run_process(
            [str(FfmpegService.FFPROBE_PATH), "-v", "error", "-show_entries",
             "format=duration", "-of", "json", str(path)],
            check=True, stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return float(json.loads(result.stdout)["format"]["duration"])

    @staticmethod
    def cut_from_end(
        input_path: Path,
        output_path: Path,
        *,
        seconds: int,
        duration: int | None = None,
    ) -> Path:
        """从文件末尾向前定位 seconds 秒，复制所有流，默认一直剪到末尾。"""
        if seconds <= 0 or (duration is not None and duration <= 0):
            raise ValueError("Offset and duration must be positive")
        command = [str(FfmpegService.FFMPEG_PATH), "-y", "-sseof", f"-{seconds}"]
        if duration is not None:
            command.extend(["-t", str(duration)])
        command.extend([
            "-i", str(input_path),
            "-map", "0",
            "-c", "copy",
            "-avoid_negative_ts", "1",
            str(output_path),
        ])
        logger.debug("Running command: %s", command)
        task_manager.run_process(
            command, check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        logger.info("Generated clip: %s", output_path)
        return output_path


ffmpeg_service = FfmpegService()
