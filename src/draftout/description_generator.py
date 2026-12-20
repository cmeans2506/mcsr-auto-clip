from datetime import datetime
from pathlib import Path

import util
from base.base_description_generator import BaseDescriptionGenerator
from config import config
from draftout.draftout_service import API, MatchData
from translator import translate


class DescriptionGenerator(BaseDescriptionGenerator):
    def __init__(self, match: MatchData, video_path: Path):
        super().__init__(video_path)
        self.match = match

    def generate_sub_template(self):
        match = self.match
        players = match.participants
        names = {p.uuid: p.username for p in players}
        scores = dict.fromkeys(names, 0)
        goals = sorted(match.goals, key=lambda g: g.index)
        board = [f"{g.index + 1}. {g.label}" for g in goals]
        timeline = []
        short_timeline = []
        completed = sorted((g for g in goals if g.completed),
                           key=lambda g: (g.completedAtMs is None, g.completedAtMs or 0))
        reliable = True
        for goal in completed:
            scorer = goal.completedByUuid
            if scorer in scores:
                scores[scorer] += 1
            if scorer not in scores or goal.completedAtMs is None:
                reliable = False
            time = util.ts_to_str_sec(goal.completedAtMs) or "??:??"
            score = ":".join(map(str, scores.values())) if reliable else "?"
            event = f"{time} {names.get(scorer, '?')} #{goal.index + 1}"
            timeline.append(f"{event} {goal.label}  {score}")
            short_timeline.append(f"{event}  {score}")
        # Reserve room for the shared metadata. Keep every event and reference the numbered board.
        if sum(map(len, board + timeline)) > 1400:
            timeline = short_timeline
        if not reliable or any(scores[p.uuid] != p.score for p in players):
            timeline.append(translate("DraftoutDescriptionGenerator", "Incomplete scoring data. See final score below."))

        date = datetime.fromtimestamp(match.completedAt / 1000)
        result = ":".join(str(p.score) for p in players)
        ratings = [f"{p.username} {p.eloAfter}" + (f" ({p.eloChange:+})" if p.eloChange is not None else "")
                   for p in players if p.eloAfter is not None]
        return "\n".join([
            " VS ".join(names.values()),
            "■ " + translate("DraftoutDescriptionGenerator", "Board"), *board,
            "", "■ " + translate("DraftoutDescriptionGenerator", "Scoring timeline"),
            *(timeline or [translate("DraftoutDescriptionGenerator", "No goals scored")]),
            "", "■ " + translate("DraftoutDescriptionGenerator", "Match details"),
            f"#{match.id} / {match.matchType} / {match.outcome} / {result} / {util.ts_to_str_sec(match.durationMs)}",
            f"{date:%Y-%m-%d %H:%M:%S} / Seed {match.seed}",
            *(["Elo " + " / ".join(ratings)] if ratings else []),
        ])

    def generate_upload_reason(self):
        rule = getattr(config.upload_setting.draftout, self.match.matchType)
        if not rule.enabled:
            return translate("DraftoutDescriptionGenerator", "Disabled")
        return " / ".join([self.match.matchType, "finished + forfeited" if rule.allow_forfeit else "finished",
                           (translate("DraftoutDescriptionGenerator", "Win required") if rule.require_win
                            else translate("DraftoutDescriptionGenerator", "Any winner")),
                           f"{translate('DraftoutDescriptionGenerator', 'My score')} ≥ {rule.min_score}"])

    def generate_about_info(self):
        return f"{API}/{self.match.participants[0].username}/{self.match.id}"
