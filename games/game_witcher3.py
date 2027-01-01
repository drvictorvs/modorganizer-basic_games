from pathlib import Path
from typing import List

from PyQt6.QtCore import QDir, QFileInfo

import mobase

from ..basic_features import BasicGameSaveGameInfo
from ..basic_features.basic_save_game_info import BasicGameSaveGame
from ..basic_game import BasicGame
from .mo2_support.layout import LayoutChecker, profile_mods


def _legacy_target(name: str) -> str | None:
    key = name.casefold()
    if key in ("mods", "dlc", "bin"):
        return ""
    if key.startswith("mod"):
        return "Mods"
    if key.startswith("dlc"):
        return "dlc"
    return None


def _route(name: str, entry: mobase.FileTreeEntry) -> str | None:
    return _legacy_target(name) if isinstance(entry, mobase.IFileTree) else None


class Witcher3SaveGame(BasicGameSaveGame):
    def allFiles(self):
        return [self._filepath.name, self._filepath.name.replace(".sav", ".png")]


class Witcher3Game(BasicGame, mobase.IPluginFileMapper):
    Name = "Witcher 3 Support Plugin"
    Author = "Holt59"
    Version = "1.1.0"

    GameName = "The Witcher 3: Wild Hunt"
    GameShortName = "witcher3"
    GameNexusName = "witcher3"
    GameNexusId = 952
    GameSteamId = [499450, 292030]
    GameGogId = [1640424747, 1495134320, 1207664663, 1207664643]
    GameBinary = "bin/x64/witcher3.exe"
    # Next-gen installs may ship only the DX12 build (no bin/x64).
    _DX12_BINARY = "bin/x64_dx12/witcher3.exe"
    GameDataPath = "%GAME_PATH%"
    GameSaveExtension = "sav"
    GameDocumentsDirectory = "%DOCUMENTS%/The Witcher 3"
    GameSavesDirectory = "%GAME_DOCUMENTS%/gamesaves"
    GameSupportURL = (
        r"https://github.com/ModOrganizer2/modorganizer-basic_games/wiki/"
        "Game:-The-Witcher-3"
    )

    def __init__(self):
        BasicGame.__init__(self)
        mobase.IPluginFileMapper.__init__(self)

    def init(self, organizer: mobase.IOrganizer):
        if not super().init(organizer):
            return False
        self._register_feature(LayoutChecker(_route))
        self._register_feature(BasicGameSaveGameInfo(lambda s: s.with_suffix(".png")))
        return True

    def executables(self) -> list[mobase.ExecutableInfo]:
        game = self.gameDirectory()
        return [
            mobase.ExecutableInfo(title, QFileInfo(game.absoluteFilePath(binary)))
            for title, binary in (
                ("The Witcher 3 (DX11)", self.GameBinary),
                ("The Witcher 3 (DX12)", self._DX12_BINARY),
            )
            if game.exists(binary)
        ]

    def mappings(self) -> list[mobase.Mapping]:
        # Older instances contain bare modFoo directories, including merged scripts.
        if not self.isActive():
            return []
        roots = [path for path, enabled in profile_mods(self._organizer) if enabled]
        roots.append(Path(self._organizer.overwritePath()))
        result: list[mobase.Mapping] = []
        for root in roots:
            if not root.is_dir():
                continue
            for child in root.iterdir():
                if not child.is_dir():
                    continue
                dest = _legacy_target(child.name)
                if dest:
                    target = self.gameDirectory().absoluteFilePath(dest + "/" + child.name)
                    result.append(mobase.Mapping(str(child), target, True, False))
        return result

    def binaryName(self) -> str:
        game_dir = self.gameDirectory()
        if not game_dir.exists(self.GameBinary) and game_dir.exists(self._DX12_BINARY):
            return self._DX12_BINARY
        return super().binaryName()

    def looksValid(self, directory: QDir):
        return directory.exists(self.GameBinary) or directory.exists(self._DX12_BINARY)

    def iniFiles(self):
        return ["user.settings", "input.settings"]

    def listSaves(self, folder: QDir) -> List[mobase.ISaveGame]:
        ext = self._mappings.savegameExtension.get()
        return [
            Witcher3SaveGame(path)
            for path in Path(folder.absolutePath()).glob(f"*.{ext}")
        ]
