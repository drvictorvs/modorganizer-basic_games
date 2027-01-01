# Six game plugins for Mod Organizer 2

These plugins target the Windows Basic Games API with Python 3.13, PyQt6 and
`IPluginGame.getModMappings`. Development used a Windows build reporting
MO2 2.5.2 with the December 2026 Python runtime. Earlier builds with the same
version number may lack these APIs. The plugins are experimental. No game,
mod, injector, mod manager or personal profile is bundled.

## Install and roll back

1. Close MO2. Back up `plugins/basic_games/games` **outside** the plugins
   directory. A renamed Python copy in that folder can register a duplicate game.
2. If using the overlay ZIP, merge its `plugins` directory into the directory
   containing `ModOrganizer.exe`. Allow replacement of the two game scripts
   below only after backing them up. If using the GitHub source ZIP, copy these
   items from its `games` directory into `plugins/basic_games/games` instead.

   | Item | Purpose |
   | --- | --- |
   | `mo2_support/` | Shared code, required even for one plugin |
   | `game_controlresonant.py` | New game |
   | `game_gothic1remake.py` | New game |
   | `game_divinityoriginalsin2definitiveedition.py` | New game |
   | `game_dragonagetheveilguard.py` | New Frosty bridge |
   | `game_kingdomcomedeliverance2.py` | Replaces the KCD2 plugin |
   | `game_witcher3.py` | Replaces the Witcher 3 plugin |

3. Use one game plugin per game. Move any competing implementation outside
   MO2 before starting. Make a separate test instance per game. If detection
   fails, browse to the game installation root, including for non-Steam copies.
4. Back up saves, configs, generated merges and load orders. Reinstall one
   mod at a time from its original archive or a copy of its staging folder.
   Check the install preview. Existing unpacked folders bypass archive fixes.
   Keep Vortex staging intact. Remove Vortex deployment for the game under
   test before launching with MO2 to avoid duplicate files. Rebuild conflict
   rules manually and check a disposable save first.
5. To roll back, close MO2, remove only the added scripts and shared folder,
   and restore the two original scripts from backup. A new instance keeps the
   previous archive layout and profile available for rollback.

## Game layouts

### CONTROL Resonant

Select the folder containing `CONTROLResonant.exe`. The mod root mirrors the
game root. Keep `crmods`, `data_pack2`, loader files and supporting folders
in their original relative positions. A named DLL mod folder can be placed
under `crmods`. Loose ModMenu bundles with one DLL and a matching menu JSON
are grouped under the DLL stem. Check loose proxy DLLs against the mod author's
instructions. The original Control plugin is independent.

### Gothic 1 Remake

Select the folder above `G1R`. Both the inner shipping executable and the
optional outer launcher are listed. The installer recognizes complete game
trees, native `G1R/Mods` packages with GothicMod.json, loose Unreal package
sets in `G1R/Content/Paks/~mods`, and UE4SS mod folders in
`G1R/Binaries/Win64/ue4ss/Mods`. Keep matching PAK, UTOC and UCAS files
together. Confirm UE4SS compatibility with your game build independently.
The plugin does not patch the game or install UE4SS.

### Divinity Original Sin 2 Definitive Edition

Select the folder **above** `DefEd`. Run the game first and create a player
profile with a valid `modsettings.lsx`. MO2 maps each mod's `Mods/*.pak` to
the game's Documents Mods folder, including redirected Documents locations,
and `DefEd/` to the game's Definitive Edition tree. Loose Public resources
go under `DefEd/Data/Public`. Check manually packaged assets before playing.

Launch `DefEd/bin/EoCApp.exe` through MO2. With **sync_load_order** on, the
plugin reads the installed single-part DOS2 v13 packages and generates a
virtual modsettings.lsx under the current MO2 profile. Higher numeric MO2
priority loads later. Managed UUIDs are replaced by enabled modules. The
campaign and unrelated modules are preserved. Changes to the virtual order
made in-game may be regenerated on the next launch. Edit MO2 priorities for
persistent changes. A removed package is no longer identifiable as managed.
Disable it before uninstalling and check the original template for stale entries.

If several player profiles exist, set **player_profile** to the exact player
folder in the plugin settings. Keep the same player selected in DOS2. For
unsupported packages or external load-order management, turn **sync_load_order**
off. File mapping remains active. Workshop items and dependency sorting
are outside the scope of the generator.

### Dragon Age The Veilguard

Install a compatible Frosty Mod Manager separately and initialize its
Veilguard profile. The default executable is
`FrostyModManager/FrostyModManager.exe` under the game root. For another
location, set **frosty_exe** to its full path and restart MO2. If necessary,
add the same executable to the MO2 launcher list with its own working directory.

Put each chosen `.fbmod` and companion `.archive` files at the top of its MO2
mod. Select one variant when archives contain alternatives or nested archives.
MO2 exposes these files in Frosty's `Mods/Dragon Age The Veilguard` directory.
Run Frosty **through MO2**, apply and order the mods in Frosty, then launch
from Frosty. Close Frosty before changing profiles. Check its applied list
and generated ModData after changes. Frosty owns patch generation and can
persist files outside MO2. Direct game launch does not apply a Frosty pack.

### Kingdom Come Deliverance II

Use the Steam layout with `bin/Win64MasterMasterSteamPGO/KingdomCome.exe`.
Normal mods contain `<folder>/mod.manifest` at the MO2 mod root. Each enabled
manifest contributes its mod ID or the folder name to a profile-specific
virtual `Mods/mod_order.txt`. Higher numeric priority loads later. Disable
**generate_order** for a manual order or a mixed unmanaged setup. Back up
old orders in Overwrite, especially before disabling generation.

Use `GameRoot/user.cfg` or `GameRoot/bin/Win64MasterMasterSteamPGO/` for
special files. Avoid managing the same config via MO2 profile INIs as well.
Do not duplicate those files in Root Builder. Early-loading proxy DLLs may
require a physical install or Root Builder depending on the loader.

### The Witcher 3

The mod root now mirrors the game root. Use `Mods/modExample`, `dlc/dlcExample`
and `bin/config`. A compatibility mapping also exposes legacy top-level
`modExample` and `dlcExample` directories, including merged scripts in Overwrite.
Check legacy layouts for conflicts. DX11 and DX12 appear when installed.
Run Script Merger through MO2 and review its output. This plugin does not
merge scripts or menu XML automatically.

## Verification

Run `python -m unittest discover -s plugin_tests -v` for synthetic metadata,
ordering and profile tests. On Windows, use a matching Python 3.13 interpreter
to run `python -I -S -B plugin_tests/smoke_mo2.py "C:\Path\To\MO2"`.
This loads local MO2 DLLs, so use a trusted installation. The smoke test uses
the real bindings with a simulated organizer and archive tree. It covers
registration, routing, mappings, generated load orders and executables.
It does not exercise a running game, Frosty, DLL loading by a game or a live
USVFS session.

The LSPK format reference is [Norbyte's LSLib](https://github.com/Norbyte/lslib/blob/master/LSLib/LS/PackageFormat.cs).
The new Gothic integration is independent of [upstream proposal 210](https://github.com/ModOrganizer2/modorganizer-basic_games/pull/210).
The fork retains the upstream MIT license and original plugin credits.
