import mobase

from ..basic_game import BasicGame
from .mo2_support.layout import LayoutChecker


def _route(name: str, entry: mobase.FileTreeEntry) -> str | None:
    if name in {"crmods", "modmenuconfig", "data_pack2", "presets"}:
        return ""
    if name.startswith("vaxis ") or name.endswith((".asi", ".dll", ".addon64")):
        return ""
    if isinstance(entry, mobase.IFileTree) and any(
        item.name().lower().endswith(".dll") for item in entry
    ):
        return "crmods"
    return None


class ResonantChecker(LayoutChecker):
    def _plan(self, tree: mobase.IFileTree):
        # A loose ModMenu plugin needs its DLL, menu and settings kept together.
        dlls = [e.name()[:-4] for e in tree if e.name().lower().endswith(".dll")]
        if len(dlls) == 1 and tree.exists(dlls[0] + ".menu.json"):
            if tree.exists("crmods"):
                return None
            if not all(c.isalnum() or c in "_- " for c in dlls[0]) or not dlls[0]:
                return None
            return [(entry, "crmods/" + dlls[0] + "/") for entry in tree]
        return super()._plan(tree)


class ControlResonantGame(BasicGame):
    Name = "CONTROL Resonant Support Plugin"
    Author = "drvictorvs"
    Version = "1.0.0"
    GameName = "CONTROL Resonant"
    GameShortName = "controlresonant"
    GameBinary = "CONTROLResonant.exe"
    GameSteamId = 3669870
    GameDataPath = "%GAME_PATH%"

    def init(self, organizer: mobase.IOrganizer) -> bool:
        if not super().init(organizer):
            return False
        self._register_feature(ResonantChecker(_route))
        return True
