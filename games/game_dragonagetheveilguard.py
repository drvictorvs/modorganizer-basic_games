"""Expose enabled Frosty packages to a separately installed Frosty Mod Manager."""

from pathlib import Path

from PyQt6.QtCore import QDir, QFileInfo

import mobase

from ..basic_features import BasicModDataChecker, GlobPatterns
from ..basic_game import BasicGame


class VeilguardGame(BasicGame):
    Name = "Dragon Age The Veilguard Frosty Bridge"
    Author = "drvictorvs"
    Version = "1.0.0"
    GameName = "Dragon Age: The Veilguard"
    GameShortName = "dragonagetheveilguard"
    GameSteamId = 1845910
    GameBinary = "Dragon Age The Veilguard.exe"
    GameDataPath = "FrostyModManager/Mods/Dragon Age The Veilguard"
    GameDocumentsDirectory = "%DOCUMENTS%/BioWare/Dragon Age The Veilguard"

    def settings(self) -> list[mobase.PluginSetting]:
        return [
            mobase.PluginSetting(
                "frosty_exe",
                "Full path to FrostyModManager.exe. Leave blank for the FrostyModManager "
                "folder inside the game. Restart MO2 after changing this.",
                "",
            )
        ]

    def _frosty(self) -> Path:
        organizer = getattr(self, "_organizer", None)
        if organizer is not None:
            configured = organizer.pluginSetting(self.name(), "frosty_exe")
            if isinstance(configured, str) and configured.strip():
                path = Path(configured.strip().strip('"'))
                if path.is_absolute() and path.name.lower() == "frostymodmanager.exe":
                    return path
        return Path(self.gameDirectory().absolutePath()) / "FrostyModManager" / "FrostyModManager.exe"

    def dataDirectory(self) -> QDir:
        return QDir(str(self._frosty().parent / "Mods" / "Dragon Age The Veilguard"))

    def init(self, organizer: mobase.IOrganizer) -> bool:
        if not super().init(organizer):
            return False
        self._register_feature(
            BasicModDataChecker(
                GlobPatterns(
                    valid=["*.fbmod", "*.archive", "*.fbcollection"],
                    ignore=["*.txt", "*.md", "*.jpg", "*.png"],
                )
            )
        )
        return True

    def executables(self) -> list[mobase.ExecutableInfo]:
        frosty = self._frosty()
        result: list[mobase.ExecutableInfo] = []
        if frosty.is_file():
            result.append(
                mobase.ExecutableInfo(
                    "Frosty Mod Manager (Veilguard)", QFileInfo(str(frosty))
                ).withWorkingDirectory(str(frosty.parent))
            )
        result.extend(super().executables())
        return result
