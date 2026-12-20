from pathlib import Path

import util
from base.base_cover_generator import BaseCoverGenerator
from config import config
from draftout.draftout_service import MatchData


class CoverGenerator(BaseCoverGenerator):
    def __init__(self, bg_path: Path, match: MatchData):
        super().__init__(bg_path)
        self.match = match

    def get_template_file_path(self):
        return config.template_dir / "cover_for_draftout.html"

    def should_render_html(self):
        return len(self.match.participants) == 2

    def get_render_data(self):
        logo = config.template_dir / "image" / "draftout.png"
        return dict(bg=self.get_base64(self.bg_path), players=self.match.participants,
                    font=self.get_base64(config.template_dir / "fonts" / "mc.ttf"),
                    logo=self.get_base64(logo) if logo.exists() else None,
                    queue=self.match.matchType.replace("_", " "), duration=util.ts_to_str_sec(self.match.durationMs))
