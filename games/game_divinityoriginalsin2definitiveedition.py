from pathlib import Path
from xml.etree.ElementTree import ParseError

from PyQt6.QtCore import QDir, qWarning
from PyQt6.QtWidgets import QMessageBox

import mobase

from ..basic_game import BasicGame
from .mo2_support import dos2
from .mo2_support.layout import LayoutChecker, profile_mods
from .mo2_support.profile import write_generated


def _route(name: str, entry: mobase.FileTreeEntry) -> str | None:
    if name in ("mods", "defed"):
        return ""
    if name.endswith(".pak"):
        return "Mods"
    if name in ("bin", "data"):
        return "DefEd"
    if name in ("public", "localization", "generated", "editor"):
        return "DefEd/Data"
    if name == "shared":
        return "DefEd/Data/Public"
    return None


class DivinityOriginalSin2DEGame(BasicGame, mobase.IPluginFileMapper):
    Name = "Divinity Original Sin 2 Definitive Edition Support Plugin"
    Author = "drvictorvs"
    Version = "1.0.0"
    GameName = "Divinity: Original Sin 2 - Definitive Edition"
    GameShortName = "divinityoriginalsin2definitiveedition"
    GameValidShortNames = ["divinityoriginalsin2"]
    GameSteamId = 435150
    GameBinary = "DefEd/bin/EoCApp.exe"
    GameDocumentsDirectory = "%DOCUMENTS%/Larian Studios/Divinity Original Sin 2 Definitive Edition"
    GameDataPath = "%GAME_DOCUMENTS%/Mods"
    GameSavesDirectory = "%GAME_DOCUMENTS%/PlayerProfiles"
    GameSaveExtension = "lsv"

    def __init__(self):
        BasicGame.__init__(self)
        mobase.IPluginFileMapper.__init__(self)
        self._generated: tuple[str, list[mobase.Mapping]] = ("", [])

    def init(self, organizer: mobase.IOrganizer) -> bool:
        if not super().init(organizer):
            return False
        self._register_feature(LayoutChecker(_route))
        return organizer.onAboutToRun(self._prepare)

    def settings(self) -> list[mobase.PluginSetting]:
        return [
            mobase.PluginSetting(
                "sync_load_order",
                "Generate virtual modsettings.lsx from MO2 priorities at game launch.",
                True,
            ),
            mobase.PluginSetting(
                "player_profile",
                "Exact DOS2 player profile folder name. Required if several profiles exist.",
                "",
            ),
        ]

    def modDataDirectory(self) -> str:
        return "Mods"

    def getModMappings(self) -> dict[str, list[str]]:
        return {
            "Mods": [self.dataDirectory().absolutePath()],
            "DefEd": [self.gameDirectory().absoluteFilePath("DefEd")],
        }

    def _template(self) -> Path:
        chosen = self._organizer.pluginSetting(self.name(), "player_profile")
        profiles = Path(self.savesDirectory().absolutePath())
        candidates = [
            f for f in profiles.glob("*/modsettings.lsx")
            if not chosen or f.parent.name == chosen
        ]
        if len(candidates) != 1:
            raise ValueError(
                "Create a player profile in DOS2, then set player_profile in the "
                "MO2 plugin settings to the folder containing modsettings.lsx."
            )
        return candidates[0]

    def _prepare(self, app: str, wd: QDir, args: str) -> bool:
        self._generated = ("", [])
        if not self.isActive() or Path(app).name.lower() != "eocapp.exe":
            return True
        if not self._organizer.pluginSetting(self.name(), "sync_load_order"):
            return True
        try:
            packages = [
                (pak, enabled)
                for mod, enabled in profile_mods(self._organizer)
                for pak in sorted((mod / "Mods").glob("*.pak"))
            ]
            managed, active = dos2.collect(packages)
            if not managed:
                return True
            source = self._template()
            profile = self._organizer.profilePath()
            data = dos2.render(source.read_bytes(), managed, active)
            target = write_generated(
                Path(profile), Path("dos2") / source.parent.name / source.name, data
            )
            mapping = mobase.Mapping(str(target), str(source), False, False)
            self._generated = (profile, [mapping])
            return True
        except (OSError, ValueError, ParseError) as error:
            qWarning(f"DOS2: {error}")
            QMessageBox.warning(None, "DOS2 load order", str(error))
            return False

    def mappings(self) -> list[mobase.Mapping]:
        profile, result = self._generated
        if self.isActive() and profile == self._organizer.profilePath():
            return result
        return []
