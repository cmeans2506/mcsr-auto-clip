import logging
import sys
from collections import deque
from datetime import datetime
from threading import RLock

import signals
from config import config

formatter = logging.Formatter(
    "%(asctime)s - %(name)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
)


_logs = deque(maxlen=1000)
_log_lock = RLock()


def publish_log(record):
    with _log_lock:
        entry = dict(record, id=_logs[-1]["id"] + 1 if _logs else 1)
        _logs.append(entry)
        signals.log_recorded.send(data=entry)


def subscribe_dashboard(callback):
    # Subscribe and copy under the same lock to avoid gaps or duplicate entries.
    with _log_lock:
        disconnect = signals.connect_ui(callback, include_logs=True)
        return list(_logs), disconnect


class WebLogHandler(logging.Handler):
    def emit(self, record):
        publish_log(
            dict(
                time=formatter.formatTime(record, "%Y-%m-%d %H:%M:%S"),
                level=record.levelname,
                module=record.name,
                message=logging.Formatter().format(record),
            ),
        )


def setup_logger(name=None, log_level=logging.DEBUG):
    # 获取或创建 logger
    logger = logging.getLogger(name or "main")

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    logger.setLevel(log_level)

    # 控制台输出
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    if sys.stderr:
        logger.addHandler(console_handler)

    # 文件输出 - 所有日志
    log_file = config.log_dir / f"mcsr_auto_clip_{datetime.now().strftime('%Y%m%d')}.log"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    web_handler = WebLogHandler()
    logger.addHandler(web_handler)

    return logger
