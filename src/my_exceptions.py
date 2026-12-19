from translator import translate


class PlayerNotFoundException(Exception):
    def __init__(self, nickname):
        self.nickname = nickname
        super().__init__(translate("PlayerNotFoundException", f"Player not found: {self.nickname}"))

class RankedAPIUnavailableError(Exception):
    def __init__(self, url: str, original: Exception | None = None):
        super().__init__(translate("RankedAPIUnavailableError", f"Ranked API request failed: {url}"))
        self.url = url
        self.original = original

class PacemanAPIUnavailableError(Exception):
    def __init__(self, url: str, original: Exception | None = None):
        super().__init__(translate("PacemanAPIUnavailableError", f"Paceman API request failed: {url}"))
        self.url = url
        self.original = original

class OBSConnectionException(Exception):
    def __init__(self):
        super().__init__(translate("OBSConnectionException", "OBS WebSocket connection failed! Please check if the hostname and port are configured correctly."))

class OBSReplayNotEnableError(Exception):
    def __init__(self):
        super().__init__(translate("OBSReplayNotEnableError", "OBS Replay Buffer is not enabled!"))

class BiliupNotConfiguredException(Exception):
    def __init__(self):
        super().__init__(translate("BiliupNotConfiguredException", "Cannot load mcsr_uploader.pyd."))

class BiliupLogInError(Exception):
    def __init__(self, reason):
        super().__init__(translate("BiliupLogInError", "Bilibili login failed") + f": {reason}")


class BiliupUploadError(Exception):
    def __init__(self, reason):
        super().__init__(translate("BiliupUploadError", "Bilibili upload failed") + f": {reason}")


class FfmpegNotConfiguredException(Exception):
    def __init__(self):
        super().__init__(translate("FfmpegNotConfiguredException", "ffmpeg/ffprobe not found. Please ensure FFmpeg is installed."
                         "(Download: https://github.com/BtbN/FFmpeg-Builds/releases)"))

