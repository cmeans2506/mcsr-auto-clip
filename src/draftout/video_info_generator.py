from pathlib import Path

from draftout.cover_generator import CoverGenerator
from base.base_video_info_generator import BaseVideoInfoGenerator
from config import config
from draftout.description_generator import DescriptionGenerator
from draftout.draftout_service import MatchData
from obs_controller import OBSController


class VideoInfoGenerator(BaseVideoInfoGenerator):
    def __init__(self, match: MatchData, video_path: Path, obs_controller: OBSController):
        super().__init__(video_path, obs_controller)
        self.match = match

    def get_video_title(self):
        players = " vs ".join(p.username for p in self.match.participants)
        score = ":".join(str(p.score) for p in self.match.participants)
        return f"[Draftout] {players} {score}"

    def get_video_id(self):
        return self.match.id

    def get_video_type(self):
        return "DRAFTOUT"

    def _create_cover_generator(self, bg_path):
        return CoverGenerator(bg_path, self.match)

    def generate_video_desc(self):
        if not config.use_description:
            return ""
        return DescriptionGenerator(self.match, self.video_path).generate()

    def generate_video_tags(self):
        return ["Minecraft", "MC", "MCSR", "Draftout"]
