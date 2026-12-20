from uuid import UUID

import requests
from pydantic import BaseModel

from config import config, DraftoutRule
from logger import setup_logger

logger = setup_logger(__name__)
API = "https://draftoutmc.com/api/stats"


class Participant(BaseModel):
    uuid: UUID
    username: str
    won: bool
    score: int
    eloAfter: int | None = None
    eloChange: int | None = None


class Goal(BaseModel):
    index: int
    id: str
    data: str | None = None
    completed: bool
    completedByUuid: UUID | None = None
    completedAtMs: int | None = None

    @property
    def label(self):
        name = self.id.replace("_", " ").capitalize()
        return f"{name} ({self.data})" if self.data else name


class MatchInfo(BaseModel):
    id: int
    matchType: str
    gameMode: str
    outcome: str
    completedAt: int
    durationMs: int
    participants: list[Participant]

    def qualifies(self, rule: DraftoutRule, uuid: UUID) -> bool:
        if not rule.enabled or self.gameMode != "draftout":
            return False
        if self.outcome != "finished" and not (rule.allow_forfeit and self.outcome == "forfeited"):
            return False
        return any(p.uuid == uuid and (p.won or not rule.require_win) and p.score >= rule.min_score
                   for p in self.participants)


class MatchData(MatchInfo):
    player_uuid: UUID
    goals: list[Goal]
    seed: str

    @property
    def is_valid_for_upload(self):
        rule = getattr(config.upload_setting.draftout, self.matchType)
        return self.qualifies(rule, self.player_uuid)


class DraftoutService:
    def __init__(self):
        self._session = requests.Session()
        self.processed = set()

    def _get(self, path, **params):
        response = self._session.get(f"{API}/{path}", params=params, timeout=5)
        response.raise_for_status()
        return response.json()

    def get_latest_match(self) -> MatchData | None:
        name = config.player.name
        candidates = []
        for queue, rule in config.clip_setting.draftout:
            if not rule.enabled:
                continue
            try:
                page = self._get(name, filter=queue.replace("_", "-"))
            except requests.RequestException:
                logger.warning("Draftout queue unavailable: %s", queue, exc_info=True)
                continue
            if not page.get("player"):
                continue
            uuid = UUID(page["player"]["uuid"])
            for item in page["matches"]:
                if item["completedAt"] < config.launch_time * 1000 or item["id"] in self.processed:
                    continue
                if item["matchType"] != queue or item["gameMode"] != "draftout":
                    continue
                info = MatchInfo.model_validate(item)
                if info.qualifies(rule, uuid):
                    candidates.append((info, uuid, rule))

        if not candidates:
            return None
        info, uuid, rule = max(candidates, key=lambda entry: entry[0].completedAt)
        result = self._get(f"{name}/{info.id}")
        if not result.get("match"):
            return None
        match = MatchData.model_validate({**result["match"], "player_uuid": uuid})
        if match.id != info.id or match.matchType != info.matchType or not match.qualifies(rule, uuid):
            return None
        # Keep the configured player first for all score displays and upload checks.
        match.participants.sort(key=lambda p: p.uuid != uuid)
        return match
