import xml.etree.ElementTree as ET
from pathlib import Path

from PyQt6.QtCore import QDir, qWarning
from PyQt6.QtWidgets import QMessageBox

import mobase

from ..basic_game import BasicGame
from .mo2_support.layout import LayoutChecker, directory_with, profile_mods
from .mo2_support.profile import write_generated

_BIN = "bin/Win64MasterMasterSteamPGO"


def _route(name: str, entry: mobase.FileTreeEntry) -> str | None:
    if name in ("gameroot", "root", "mod_order.txt") or directory_with(entry, "mod.manifest"):
        return ""
    if name in ("user.cfg", "system.cfg", "custom.cfg", "bin"):
        return "GameRoot"
    if name.endswith((".asi", ".dll")):
        return "GameRoot/" + _BIN
    return None


def _mod_ids(mods: list[tuple[Path, bool]]) -> list[str]:
    # Last active provider wins, including when two mods replace the same manifest.
    winners: dict[str, Path] = {}
    for mod, enabled in mods:
        if enabled:
            for path in sorted(mod.glob("*/mod.manifest")):
                key = path.parent.name.casefold()
                winners.pop(key, None)
                winners[key] = path
    ids: dict[str, str] = {}
    for folder, path in winners.items():
        try:
            value = ET.parse(path).findtext(".//modid")
        except ET.ParseError:
            qWarning(f"KCD2: invalid manifest in {folder}, using folder name")
            value = None
        key = (value or "").strip() or path.parent.name
        if not key.isprintable() or key.startswith(("#", ";")):
            raise ValueError(f"Invalid mod ID in {folder}")
        ids.pop(key.casefold(), None)
        ids[key.casefold()] = key
    return list(ids.values())


class KingdomComeDeliverance2Game(BasicGame, mobase.IPluginFileMapper):
    Name = "Kingdom Come: Deliverance 2 Support Plugin"
    Author = "TheForgotten69"
    Version = "1.1.0"

    GameName = "Kingdom Come: Deliverance II"
    GameShortName = "kingdomcomedeliverance2"
    GameNexusName = "kingdomcomedeliverance2"
    GameNexusId = 7286
    GameSteamId = [1771300]
    GameBinary = "bin/Win64MasterMasterSteamPGO/KingdomCome.exe"
    GameDataPath = "Mods"
    GameSaveExtension = "whs"
    GameDocumentsDirectory = "%GAME_PATH%"
    GameSavesDirectory = "%USERPROFILE%/Saved Games/kingdomcome2/saves"

    def __init__(self):
        BasicGame.__init__(self)
        mobase.IPluginFileMapper.__init__(self)
        self._order: tuple[str, list[mobase.Mapping]] = ("", [])

    def init(self, organizer: mobase.IOrganizer) -> bool:
        if not super().init(organizer):
            return False
        self._register_feature(LayoutChecker(_route))
        return organizer.onAboutToRun(self._write_mod_order)

    def settings(self) -> list[mobase.PluginSetting]:
        return [
            mobase.PluginSetting(
                "generate_order",
                "Use MO2 priority for mod_order.txt. Disable for manual load orders.",
                True,
            )
        ]

    def getModMappings(self) -> dict[str, list[str]]:
        return {
            "": [self.dataDirectory().absolutePath()],
            "GameRoot": [self.gameDirectory().absolutePath()],
        }

    def _write_mod_order(self, app_path: str, wd: QDir, args: str) -> bool:
        self._order = ("", [])
        if not self.isActive() or Path(app_path).name.lower() != "kingdomcome.exe":
            return True
        if not self._organizer.pluginSetting(self.name(), "generate_order"):
            return True
        try:
            ids = _mod_ids(profile_mods(self._organizer))
            if ids:
                profile = self._organizer.profilePath()
                output = write_generated(
                    Path(profile), Path("kcd2/mod_order.txt"), "\n".join(ids).encode()
                )
                dest = self.dataDirectory().absoluteFilePath("mod_order.txt")
                self._order = (profile, [mobase.Mapping(str(output), dest, False, False)])
            return True
        except (ValueError, OSError) as error:
            QMessageBox.warning(None, "KCD2 load order", str(error))
            return False

    def mappings(self) -> list[mobase.Mapping]:
        profile, result = self._order
        if self.isActive() and profile == self._organizer.profilePath():
            return result
        return []

    def iniFiles(self):
        return ["custom.cfg", "system.cfg", "user.cfg"]

    def initializeProfile(self, directory: QDir, settings: mobase.ProfileSetting):
        Path(self.dataDirectory().absolutePath()).mkdir(exist_ok=True)
        super().initializeProfile(directory, settings)
