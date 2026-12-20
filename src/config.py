import json
import re
from ipaddress import ip_address
from typing import Annotated, ClassVar

from pydantic import BaseModel, Field, ValidationError, field_validator
import time
from pathlib import Path
from datetime import datetime
import shutil
import sys
import os

import signals
from mcsr_enums import MatchType, SeedType, BastionType, EventIdType

VERSION = "v1.1.1"
app_name = "mcsr auto clip"
config_dir = Path(os.environ["APPDATA"]) / app_name
config_dir.mkdir(parents=True, exist_ok=True)
# ==========================================
# 默认配置
# ==========================================

DEFAULT_PLAYER = {
    "name": "Cmeans",
    "uuid": "3affdb407396456abcca42dbeb102331"
}

DEFAULT_MATCH = {
    "max_time": 720000,
    "seed_type": ["BURIED_TREASURE", "SHIPWRECK", "VILLAGE", "DESERT_TEMPLE", "RUINED_PORTAL"],
    "bastion_type": ["BRIDGE", "STABLES", "HOUSING", "TREASURE"]
}

EMPTY_MATCH = {"max_time": 0, "seed_type": [], "bastion_type": []}

DEFAULT_CLIP_SETTING = {
    "ranked": {
        "CASUAL_MATCH": EMPTY_MATCH,
        "RANKED_MATCH": {**DEFAULT_MATCH, "max_time": 720000},
        "PRIVATE_ROOM_MATCH": {**DEFAULT_MATCH, "max_time": 660000},
        "EVNET_MODE_MATCH": EMPTY_MATCH
    },
    "rsg": {
        "rsg.enter_nether": 0, "rsg.enter_bastion": 0, "rsg.enter_fortress": 0,
        "rsg.first_portal": 540000, "rsg.enter_stronghold": 660000,
        "rsg.enter_end": 720000, "rsg.credits": 900000
    }
}

DEFAULT_UPLOAD_SETTING = {
    "ranked": {
        "CASUAL_MATCH": EMPTY_MATCH,
        "RANKED_MATCH": {**DEFAULT_MATCH, "max_time": 660000},
        "PRIVATE_ROOM_MATCH": {**DEFAULT_MATCH, "max_time": 600000},
        "EVNET_MODE_MATCH": EMPTY_MATCH
    },
    "rsg": {
        "rsg.enter_nether": 0, "rsg.enter_bastion": 0, "rsg.enter_fortress": 0,
        "rsg.first_portal": 480000, "rsg.enter_stronghold": 600000,
        "rsg.enter_end": 660000, "rsg.credits": 840000
    }
}


def get_working_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    else:
        return Path(__file__).parent.parent


Milliseconds = Annotated[int, Field(ge=0, lt=3_600_000)]


class MatchSetting(BaseModel):
    max_time: Milliseconds
    seed_type: list[SeedType]
    bastion_type: list[BastionType]


class DraftoutRule(BaseModel):
    enabled: bool = True
    allow_forfeit: bool = False
    require_win: bool = True
    min_score: int = Field(default=0, ge=0)


class DraftoutSettings(BaseModel):
    competitive: DraftoutRule = Field(default_factory=DraftoutRule)
    quick_play: DraftoutRule = Field(default_factory=DraftoutRule)
    lobby: DraftoutRule = Field(default_factory=DraftoutRule)


class Setting(BaseModel):
    draftout: DraftoutSettings = Field(default_factory=DraftoutSettings)
    ranked: dict[str, MatchSetting]
    rsg: dict[EventIdType, Milliseconds]

    @field_validator("ranked")
    @classmethod
    def validate_match_types(cls, ranked):
        if ranked.keys() - MatchType.__members__.keys():
            raise ValueError("Unknown match type")
        return ranked


class Player(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9_]{1,16}$")
    uuid: str


class Config(BaseModel):
    launch_fields: ClassVar = {"player", "base_dir", "ranked_job", "draftout_job", "rsg_job", "use_death_clip", "clean_raw_file"}
    timing_fields: ClassVar = {"clip_setting", "upload_setting"}

    player: Player = Field(default_factory=lambda: Player(**DEFAULT_PLAYER))
    clip_setting: Setting = Field(default_factory=lambda: Setting(**DEFAULT_CLIP_SETTING))
    upload_setting: Setting = Field(default_factory=lambda: Setting(**DEFAULT_UPLOAD_SETTING))
    launch_time: float = Field(default_factory=time.time, exclude=True)
    base_dir: Path = Field(default=Path.home() / "Desktop" / "mcsr videos")
    working_dir: Path = Field(default_factory=get_working_dir, exclude=True)

    lang: str = Field(default="en", pattern="^(en|zh_CN)$")

    host: str = Field(default="localhost", max_length=253)
    port: int = Field(default=4455, ge=1, le=65535)

    password: str = ""
    open_web_on_start: bool = False
    notification_enabled: bool = True
    notify_upload_success: bool = True
    notify_upload_failed: bool = True
    notify_clip_success: bool = False
    notify_clip_failed: bool = True
    notify_new_pb: bool = True
    notify_obs_disconnected: bool = True

    auto_start: bool = Field(default=False)
    use_cover: bool = Field(default=False)
    use_description: bool = Field(default=False)
    use_upload: bool = Field(default=False)
    use_rsg_pb: bool = Field(default=False)

    extra_seconds_ranked: int = Field(default=15, ge=0, le=60)
    extra_seconds_draftout: int = Field(default=15, ge=0, le=60)
    extra_seconds_rsg: int = Field(default=0, ge=-30, le=30)
    wait_for_datapack: int = Field(default=20, ge=0, le=60)

    clean_raw_file: bool = Field(default=True)
    use_death_clip: bool = Field(default=True)
    ranked_job: bool = Field(default=True)
    draftout_job: bool = Field(default=False)
    rsg_job: bool = Field(default=True)
    death_clip_duration: int = Field(default=20, ge=1, le=120)
    death_clip_ahead_seconds: int = Field(default=0, ge=-20, le=20)

    @field_validator("host")
    @classmethod
    def validate_host(cls, host: str) -> str:
        try:
            ip_address(host)
        except ValueError:
            if re.fullmatch(r"[0-9.]+", host) or not all(
                re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", part)
                for part in host.split(".")
            ):
                raise ValueError("Invalid OBS host") from None
        return host

    @classmethod
    def input_ranges(cls):
        return {
            name: (field["minimum"], field["maximum"])
            for name, field in cls.model_json_schema()["properties"].items()
            if "minimum" in field and "maximum" in field
        }

    def public_config(self):
        data = self.model_dump(mode="json", exclude={"password"})
        data["password_set"] = bool(self.password)
        return data

    @classmethod
    def section_defaults(cls, section: str):
        defaults = cls().model_dump(mode="json")
        if section == "time":
            fields = cls.timing_fields
        elif section == "system":
            fields = defaults.keys() - cls.timing_fields - cls.launch_fields - {"password"}
        else:
            raise ValueError("Unknown section")
        return {key: defaults[key] for key in fields}

    def edited(self, patch: dict) -> "Config":
        def merge(target, changes):
            if not isinstance(changes, dict) or not changes or changes.keys() - target.keys():
                raise ValueError("Unknown setting")
            for key, value in changes.items():
                if isinstance(target[key], dict):
                    merge(target[key], value)
                else:
                    target[key] = value

        if isinstance(patch.get("player"), dict) and "uuid" in patch["player"]:
            raise ValueError("Player UUID is read-only")
        data = self.model_dump(mode="json")
        merge(data, patch)
        # Strict JSON accepts serialized paths and enum values without coercing numbers or booleans.
        return Config.model_validate_json(json.dumps(data), strict=True, extra="forbid")

    @property
    def rsg_video_dir(self) -> Path:
        path = self.base_dir / "rsg"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def ranked_video_dir(self) -> Path:
        path = self.base_dir / "ranked"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def death_clip_dir(self) -> Path:
        path = self.base_dir / "death_clip" / datetime.now().strftime("%Y%m%d")
        path.mkdir(parents=True, exist_ok=True)

        if not (path / "concat.bat").exists():
            shutil.copy(self.working_dir / "scripts" / "concat.bat", path)
        return path

    @property
    def template_dir(self) -> Path:
        path = self.working_dir / "templates"
        return path

    @property
    def assets_dir(self) -> Path:
        path = self.working_dir / "assets"
        return path

    @property
    def translation_dir(self) -> Path:
        path = self.working_dir / "translations"
        return path

    @property
    def log_dir(self) -> Path:
        path = self.base_dir / "logs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def update(self, patch: dict):
        candidate = self.edited(patch)
        if "base_dir" in patch and not candidate.base_dir.is_dir():
            raise ValueError("base_dir")
        candidate.save()
        for key in patch:
            setattr(self, key, getattr(candidate, key))
        signals.config_updated.send(data=self.public_config())

    def save(self):
        tmp = config_dir / "config.json.tmp"
        tmp.write_text(self.model_dump_json(indent=2), encoding="utf8")
        tmp.replace(config_dir / "config.json")

    @classmethod
    def from_config_dir(cls, conf_dir: Path):
        config_file_path = conf_dir / "config.json"
        if not config_file_path.exists():
            instance = Config()
            return instance

        with open(config_file_path, "r", encoding="utf8") as f:
            file_content = f.read()
        try:
            instance = Config.model_validate_json(file_content)
        except ValidationError as exc:
            if exc.errors()[0]['type'] == "json_invalid":
                print(f"Invalid format in 'config.json': {exc.errors()[0]['msg']}")
            else:
                print(f"Error parsing 'config.json' at {'.'.join(exc.errors()[0]['loc'])}, "
                      f"{exc.errors()[0]['msg']}. Input received: {exc.errors()[0]['input']}")
            print("Falling back to default configuration.")
            instance = Config()
        return instance

config = Config.from_config_dir(config_dir)


if __name__ == "__main__":
    print(Config.model_fields["player"].default_factory())
    print(Config.model_fields["host"].default)
    print(config)
