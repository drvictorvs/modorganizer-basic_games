from PyQt6.QtCore import QFileInfo

import mobase

from ..basic_game import BasicGame
from .mo2_support.layout import LayoutChecker, directory_with

_WIN64 = "G1R/Binaries/Win64"
_PAKS = "G1R/Content/Paks/~mods"
_BINARY = "G1R-Win64-Shipping.exe"


def _route(name: str, entry: mobase.FileTreeEntry) -> str | None:
    if name in ("g1r", "engine"):
        return ""
    if name in ("content", "binaries"):
        return "G1R"
    if name == "ue4ss" or name.endswith((".dll", ".asi", ".addon64")):
        return _WIN64
    if name == "mods" and isinstance(entry, mobase.IFileTree):
        if any(directory_with(child, "GothicMod.json") for child in entry):
            return "G1R"
        if any(directory_with(child, "Scripts/main.lua", "dlls/main.dll", "enabled.txt")
               for child in entry):
            return _WIN64 + "/ue4ss"
        return None
    if directory_with(entry, "GothicMod.json"):
        return "G1R/Mods"
    if name == "~mods":
        return "G1R/Content/Paks"
    if name.endswith((".pak", ".utoc", ".ucas", ".sig")):
        return _PAKS
    if directory_with(entry, "Scripts/main.lua", "dlls/main.dll", "enabled.txt"):
        return _WIN64 + "/ue4ss/Mods"
    return None


class GothicRemakeGame(BasicGame):
    Name = "Gothic 1 Remake Support Plugin"
    Author = "drvictorvs"
    Version = "1.0.0"
    GameName = "Gothic 1 Remake"
    GameShortName = "gothic1remake"
    GameSteamId = 1297900
    GameBinary = _WIN64 + "/" + _BINARY
    GameDataPath = "%GAME_PATH%"
    GameDocumentsDirectory = "%USERPROFILE%/AppData/Local/G1R/Saved/Config/Windows"
    GameSavesDirectory = "%USERPROFILE%/AppData/Local/G1R/Saved/SaveGames"
    GameSaveExtension = "sav"

    def init(self, organizer: mobase.IOrganizer) -> bool:
        if not super().init(organizer):
            return False
        self._register_feature(LayoutChecker(_route))
        return True

    def executables(self) -> list[mobase.ExecutableInfo]:
        result = super().executables()
        game = self.gameDirectory()
        if game.exists(_BINARY):
            result.append(
                mobase.ExecutableInfo(
                    "Gothic 1 Remake (launcher)",
                    QFileInfo(game.absoluteFilePath(_BINARY)),
                )
            )
        return result
