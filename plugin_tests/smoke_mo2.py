"""Windows smoke test with real MO2 bindings and a temporary mock organizer.

Use a matching 64-bit Python with -I -S -B. Pass your trusted MO2 directory.
Does not run MO2, a mod, a game, or a launcher.
"""

import ctypes
import importlib
import os
import sys
import tempfile
import types
from pathlib import Path

mo = Path(sys.argv[1]).resolve()
libs = mo / "plugins/plugin_python/libs"
handles = [os.add_dll_directory(str(d)) for d in (mo, mo / "dlls", libs, libs / "PyQt6")]
for dll in ("Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll"):
    ctypes.WinDLL(str(mo / "dlls" / dll))
sys.path.insert(0, str(libs))

import mobase  # noqa: E402

# Skip BasicGame.setup() and discovery of unrelated games.
package = types.ModuleType("basic_games")
package.__path__ = [str(mo / "plugins/basic_games")]
sys.modules["basic_games"] = package
from basic_games.basic_game import BasicGame  # noqa: E402

for store in ("steam", "gog", "epic", "origin", "eadesktop"):
    setattr(BasicGame, store + "_games", {})
games = types.ModuleType("basic_games.games")
games.__path__ = [str(Path(__file__).resolve().parents[1] / "games")]
sys.modules["basic_games.games"] = games


def loadgame(short):
    module = importlib.import_module("basic_games.games.game_" + short)
    classes = [
        c for c in vars(module).values()
        if isinstance(c, type) and issubclass(c, BasicGame) and c is not BasicGame
    ]
    assert len(classes) == 1
    return classes[0]()


class Host:
    def __init__(self, game, profile):
        self.game = game
        self.profile = profile
        self.paths = []
        self.disabled = set()
        self.options = {"sync_load_order": True, "generate_order": True}

    def gameFeatures(self):
        return self

    def registerFeature(self, game, feature, *args):
        if isinstance(feature, mobase.ModDataChecker):
            self.checker = feature
        return True

    def onAboutToRun(self, callback):
        self.callback = callback
        return True

    def managedGame(self):
        return self.game

    def pluginSetting(self, plugin, key):
        return self.options.get(key, "")

    def modList(self):
        return self

    def allModsByProfilePriority(self):
        return [str(p) for p in reversed(self.paths)]

    def priority(self, name):
        return self.paths.index(Path(name))

    def state(self, name):
        if Path(name) in self.disabled:
            return mobase.ModState.EXISTS
        return mobase.ModState.ACTIVE

    def getMod(self, name):
        return types.SimpleNamespace(
            absolutePath=lambda: name,
            isBackup=lambda: False,
            isForeign=lambda: False,
            isSeparator=lambda: False,
            isOverwrite=lambda: False,
        )

    def profilePath(self):
        return str(self.profile)

    def overwritePath(self):
        return str(self.profile / "overwrite")


class Tree:
    """Only the archive operations used by these plugins. No disk extraction."""

    def __init__(self, name="", parent=None, directory=True):
        self.key = name
        self.parent = parent
        self.directory = directory
        self.items = {}

    @property
    def __class__(self):
        return mobase.IFileTree if self.directory else mobase.FileTreeEntry

    def __iter__(self):
        return iter(self.items.values())

    def __len__(self):
        return len(self.items)

    def name(self):
        return self.key

    def add(self, path, directory=False):
        first, _, rest = path.partition("/")
        child = self.items.setdefault(
            first.lower(), Tree(first, self, bool(rest) or directory)
        )
        return child.add(rest, directory) if rest else child

    def exists(self, path):
        first, _, rest = path.partition("/")
        found = self.items.get(first.lower())
        return found is not None and (not rest or found.exists(rest))

    def detach(self):
        del self.parent.items[self.key.lower()]

    def merge(self, entry):
        for child in list(entry):
            child.detach()
            self.items[child.key.lower()] = child
            child.parent = self

    def move(self, entry, dest):
        parent = self.add(dest.rstrip("/"), True)
        if entry.key.lower() in parent.items:
            return False
        entry.detach()
        parent.items[entry.key.lower()] = entry
        entry.parent = parent
        return True


def check(host, source, expected):
    tree = Tree()
    for name in source:
        tree.add(name)
    checker = host.checker
    status = checker.dataLooksValid(tree)
    assert status != mobase.ModDataChecker.INVALID, source
    if status == mobase.ModDataChecker.FIXABLE:
        checker.fix(tree)
    assert checker.dataLooksValid(tree) == mobase.ModDataChecker.VALID, source
    assert all(tree.exists(name) for name in expected), expected


def smoke(root):
    examples = {
        "controlresonant": ("Demo/Demo.dll", "crmods/Demo/Demo.dll"),
        "divinityoriginalsin2definitiveedition": ("Wrap/Demo.pak", "Mods/Demo.pak"),
        "dragonagetheveilguard": ("test.fbmod", "test.fbmod"),
        "gothic1remake": ("a.pak", "G1R/Content/Paks/~mods/a.pak"),
        "kingdomcomedeliverance2": ("user.cfg", "GameRoot/user.cfg"),
        "witcher3": ("modA/content/a", "Mods/modA/content/a"),
    }
    for short, (source, dest) in examples.items():
        game = loadgame(short)
        folder = root / short
        host = Host(game, root)
        game.setGamePath(str(folder))
        binary = folder / game.GameBinary
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.touch()
        assert game.init(host) and game.looksValid(game.gameDirectory())
        assert game.gameShortName() == short
        assert mobase.IPluginGame.getModMappings(game) == game.getModMappings()
        assert game.executables()
        check(host, [source], [dest])
        if short == "controlresonant":
            check(host, ["Demo.dll", "demo.menu.json", "Demo.ini"],
                  ["crmods/Demo/Demo.dll", "crmods/Demo/Demo.ini"])
        if short == "divinityoriginalsin2definitiveedition":
            from PyQt6.QtCore import QDir

            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from test_profiles import A, B, C, TEMPLATE, package, uuids

            players = folder / "PlayerProfiles"
            settings = players / "Player" / "modsettings.lsx"
            settings.parent.mkdir(parents=True)
            settings.write_bytes(TEMPLATE)
            game.savesDirectory = lambda: QDir(str(players))
            for uid in (B, A):
                host.paths.append(folder / uid)
                package(folder / uid / "Mods" / (uid + ".pak"), uid)
            assert host.callback(str(binary), None, "")
            assert uuids(Path(game.mappings()[0].source).read_bytes()) == [C, B, A]
            host.disabled.add(folder / A)
            assert host.callback(str(binary), None, "")
            assert uuids(Path(game.mappings()[0].source).read_bytes()) == [C, B]
            assert settings.read_bytes() == TEMPLATE
            assert host.callback("utility.exe", None, "") and not game.mappings()
        if short == "dragonagetheveilguard":
            frosty = root / "FrostyModManager.exe"
            frosty.touch()
            host.options["frosty_exe"] = str(frosty)
            assert len(game.executables()) == 2
            assert Path(game.dataDirectory().absolutePath()) == (
                root / "Mods/Dragon Age The Veilguard"
            )
        if short == "gothic1remake":
            check(host, ["Mods/Example/Scripts/main.lua"],
                  ["G1R/Binaries/Win64/ue4ss/Mods/Example/Scripts/main.lua"])
            check(host, ["Mods/Example/GothicMod.json"],
                  ["G1R/Mods/Example/GothicMod.json"])
        if short == "kingdomcomedeliverance2":
            for tag in ("Late Mod", "EARLY", "OFF"):
                mod = root / tag
                manifest = mod / tag / "mod.manifest"
                manifest.parent.mkdir(parents=True)
                manifest.write_text(f"<info><modid>{tag}</modid></info>")
                host.paths.append(mod)
            host.disabled.add(root / "OFF")
            assert host.callback(str(binary), None, "")
            assert Path(game.mappings()[0].source).read_text() == "Late Mod\nEARLY"
            host.profile = root / "another"
            assert not game.mappings()
        if short == "witcher3":
            check(host, ["Wrapper/bin/a", "Wrapper/Mods/modOne/data"],
                  ["bin/a", "Mods/modOne/data"])
            host.paths.append(root / "legacy")
            (root / "legacy/modOne").mkdir(parents=True)
            assert Path(game.mappings()[0].destination) == folder / "Mods/modOne"
            dx12 = folder / "bin/x64_dx12/witcher3.exe"
            dx12.parent.mkdir()
            dx12.touch()
            assert len(game.executables()) == 2
            binary.unlink()
            assert game.looksValid(game.gameDirectory())
            assert len(game.executables()) == 1
        print("OK", short)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        smoke(Path(tmp))
