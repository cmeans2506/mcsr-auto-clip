from enum import Enum, StrEnum
from translator import translate

class MatchType(Enum):
    CASUAL_MATCH = 1
    RANKED_MATCH = 2
    PRIVATE_ROOM_MATCH = 3
    EVNET_MODE_MATCH = 4

    @property
    def label(self):
        return {
            self.CASUAL_MATCH: translate("MatchType", "Casual Match"),
            self.RANKED_MATCH: translate("MatchType", "Ranked Match"),
            self.PRIVATE_ROOM_MATCH: translate("MatchType", "Private Room Match"),
            self.EVNET_MODE_MATCH: translate("MatchType", "Event Mode Match"),
        }.get(self, "")


class SeedType(StrEnum):
    BURIED_TREASURE = "BURIED_TREASURE"
    SHIPWRECK = "SHIPWRECK"
    VILLAGE = "VILLAGE"
    DESERT_TEMPLE = "DESERT_TEMPLE"
    RUINED_PORTAL = "RUINED_PORTAL"

    @property
    def label(self):
        return {
            self.BURIED_TREASURE: translate("SeedType", "Buried Treasure"),
            self.SHIPWRECK: translate("SeedType", "Shipwreck"),
            self.VILLAGE: translate("SeedType", "Village"),
            self.DESERT_TEMPLE: translate("SeedType", "Desert Temple"),
            self.RUINED_PORTAL: translate("SeedType", "Ruined Portal"),
        }.get(self, "")


class BastionType(StrEnum):
    BRIDGE = "BRIDGE"
    STABLES = "STABLES"
    HOUSING = "HOUSING"
    TREASURE = "TREASURE"

    @property
    def label(self):
        return {
            self.BRIDGE: translate("BastionType", "Bridge"),
            self.STABLES: translate("BastionType", "Stables"),
            self.HOUSING: translate("BastionType", "Housing"),
            self.TREASURE: translate("BastionType", "Treasure"),
        }.get(self, "")


class TimelineType(StrEnum):
    ENTER_THE_NETHER = "story.enter_the_nether"
    FIND_BASTION = "nether.find_bastion"
    FIND_FORTRESS = "nether.find_fortress"
    BLIND_TRAVEL = "projectelo.timeline.blind_travel"
    FOLLOW_ENDER_EYE = "story.follow_ender_eye"
    ENTER_THE_END = "story.enter_the_end"
    KILL_DRAGON = "end.kill_dragon"
    DEATH = "projectelo.timeline.death"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, value):
        # 当收到不在定义范围内的字符串时，统一返回 UNKNOWN
        return cls.UNKNOWN

    @property
    def label(self):
        return {
            self.ENTER_THE_NETHER: translate("TimelineType", "Nether"),
            self.FIND_BASTION: translate("TimelineType", "Bastion"),
            self.FIND_FORTRESS: translate("TimelineType", "Fortress"),
            self.BLIND_TRAVEL: translate("TimelineType", "Blind"),
            self.FOLLOW_ENDER_EYE: translate("TimelineType", "Stronghold"),
            self.ENTER_THE_END: translate("TimelineType", "End"),
            self.KILL_DRAGON: translate("TimelineType", "Dragon Kill"),
        }.get(self, "")


class EventIdType(StrEnum):
    ENTER_NETHER = "rsg.enter_nether"
    ENTER_BASTION = "rsg.enter_bastion"
    ENTER_FORTRESS = "rsg.enter_fortress"
    FIRST_PORTAL = "rsg.first_portal"
    SECOND_PORTAL = "rsg.second_portal"
    ENTER_STRONGHOLD = "rsg.enter_stronghold"
    ENTER_END = "rsg.enter_end"
    FINISH = "rsg.credits"

    @property
    def label(self):
        return {
            self.ENTER_NETHER: translate("EventIdType", "Enter Nether"),
            self.ENTER_BASTION: translate("EventIdType", "Enter Bastion"),
            self.ENTER_FORTRESS: translate("EventIdType", "Enter Fortress"),
            self.FIRST_PORTAL: translate("EventIdType", "First Portal"),
            self.SECOND_PORTAL: translate("EventIdType", "Second Portal"),
            self.ENTER_STRONGHOLD: translate("EventIdType", "Enter Stronghold"),
            self.ENTER_END: translate("EventIdType", "Enter End"),
            self.FINISH: translate("EventIdType", "Finish"),
        }.get(self, "")

    @property
    def abbr(self):
        return {
            self.ENTER_NETHER: translate("EventIdType", "NE"),
            self.ENTER_BASTION: translate("EventIdType", "Bas"),
            self.ENTER_FORTRESS: translate("EventIdType", "Fort"),
            self.FIRST_PORTAL: translate("EventIdType", "Blind"),
            self.SECOND_PORTAL: translate("EventIdType", "Second Portal"),
            self.ENTER_STRONGHOLD: translate("EventIdType", "SH"),
            self.ENTER_END: translate("EventIdType", "EE"),
            self.FINISH: translate("EventIdType", "Finish"),
        }.get(self, "")

