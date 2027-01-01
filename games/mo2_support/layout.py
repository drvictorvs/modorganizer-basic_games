"""Translate common archive layouts into the folders used by MO2."""

from collections.abc import Callable
from pathlib import Path

import mobase

# An empty destination means leave this entry at the archive root.
Route = Callable[[str, mobase.FileTreeEntry], str | None]


def directory_with(entry: mobase.FileTreeEntry, *names: str) -> bool:
    return isinstance(entry, mobase.IFileTree) and any(
        entry.exists(name) for name in names
    )


class LayoutChecker(mobase.ModDataChecker):
    """Only offer a fix when every payload has an unambiguous, free destination."""

    def __init__(self, route: Route):
        super().__init__()
        self.route = route

    def _plan(
        self, tree: mobase.IFileTree
    ) -> list[tuple[mobase.FileTreeEntry, str]] | None:
        moves: list[tuple[mobase.FileTreeEntry, str]] = []
        payload = False
        for entry in tree:
            name = entry.name().casefold()
            if name in ("license", "meta.ini") or name.endswith(
                (".txt", ".md", ".png", ".jpg", ".url")
            ):
                continue
            dest = self.route(name, entry)
            if dest is None:
                return None
            payload = True
            if dest:
                if tree.exists(dest + "/" + entry.name()):
                    return None
                moves.append((entry, dest + "/"))
        return moves if payload else None

    def wrapper(self, tree: mobase.IFileTree) -> mobase.IFileTree | None:
        """Unwrap only a single folder when its children match a known layout."""
        if len(tree) != 1:
            return None
        entry = next(iter(tree))
        if isinstance(entry, mobase.IFileTree) and self._plan(entry) is not None:
            return entry
        return None

    def dataLooksValid(
        self, filetree: mobase.IFileTree
    ) -> mobase.ModDataChecker.CheckReturn:
        plan = self._plan(filetree)
        if plan is None:
            if self.wrapper(filetree) is not None:
                return mobase.ModDataChecker.FIXABLE
            return mobase.ModDataChecker.INVALID
        return mobase.ModDataChecker.FIXABLE if plan else mobase.ModDataChecker.VALID

    def fix(self, filetree: mobase.IFileTree) -> mobase.IFileTree:
        if self._plan(filetree) is None:
            wrapper = self.wrapper(filetree)
            if wrapper is not None:
                filetree.merge(wrapper)
                wrapper.detach()
        for entry, target in self._plan(filetree) or []:
            if not filetree.move(entry, target):
                raise ValueError(f"Could not place {entry.name()} in {target}")
        return filetree


def profile_mods(organizer: mobase.IOrganizer) -> list[tuple[Path, bool]]:
    """Include disabled mods for identifying managed UUIDs. Highest priority last."""
    mods = organizer.modList()
    result: list[tuple[Path, bool]] = []
    for name in sorted(mods.allModsByProfilePriority(), key=mods.priority):
        mod = mods.getMod(name)
        if not mod or mod.isBackup() or mod.isForeign() or mod.isSeparator():
            continue
        if mod.isOverwrite():
            continue
        result.append(
            (Path(mod.absolutePath()), bool(mods.state(name) & mobase.ModState.ACTIVE))
        )
    return result
