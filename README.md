# Forever NPC Abilities

Shows known NPC abilities and spell details to the in-game tooltip. It uses a bundled NPC and spell database to show ability names, icons, and available details such as range, cast time, spell school and dispel type.

## Install

### CurseForge app

- Open the [Forever NPC Abilities project page](https://www.curseforge.com/wow/addons/forever-npc-abilities) and select **Install** to open it in the CurseForge app. You can also search for **Forever NPC Abilities** in the app's World of Warcraft category.

### Manual installation

- Download the addon from the [Forever NPC Abilities project page](https://www.curseforge.com/wow/addons/forever-npc-abilities), then copy the `ForeverNPCAbilities` folder into the game's `Interface\AddOns` folder.


## Ability data

The bundled catalog includes NPC abilities that appear immediately when you hover a listed NPC, whether it is friendly, neutral, or hostile. Neutral NPCs can be enabled or disabled separately in the options. Vehicle units are also supported when their NPC ID is present in the catalog. Automatic combat-log learning is disabled because this Forever client blocks the addon's combat-log event registration. Previously saved observations remain available, but NPCs missing from the catalog will not be learned automatically.

The generic Dazed effect is excluded from known and previously observed ability lists.

The bundled catalog also includes the original NpcAbilities Classic NPC-to-spell mappings and English spell data. For NPCs in that catalog, abilities appear immediately when you hover them, with the spell icon and description where available. Imported abilities use their provided descriptions, bundled English spell data, or the game client's spell descriptions. Descriptions appear while holding the configured description key, or always if enabled in the addon options; some spells may not have a description available.

Spell school masks are bundled from Wago.Tools' Classic `SpellMisc` data (build `1.60.1.70245`), with missing records backfilled from TBC Classic (build `2.5.6.70006`). School details may be unavailable for spell IDs absent from both exports.

You can add a manually maintained catalog in `Abilities.lua`, keyed by the NPC ID shown on the [Forever Wowhead NPC database](https://www.wowhead.com/forever/npcs). Each entry is a list of ability names:

```lua
addon.Abilities = {
    [12345] = {
        "Ability name",
        "Another ability",
    },
}
```

Replace `12345` and the example names with NPC and ability data you have permission to use. The game client does not provide complete NPC spell lists, and addons cannot query Wowhead while running in-game.

### Import selected NPCs from Wowhead

The standalone importer can read the abilities shown on selected Wowhead Forever NPC pages and generate addon data. It does not scan the full NPC database; provide NPC IDs or Wowhead NPC URLs from the NPCs you want to add. The importer visits pages one at a time, and the result should be checked in-game.

Install Python 3.10 or later, then from the repository folder run:

```powershell
py -m pip install -r tools\requirements.txt
py -m playwright install chromium
py tools\update_wowhead_abilities.py --npc 246017
```

You can provide multiple IDs/URLs with repeated `--npc` options, or put one ID or URL per line in a text file and pass it with `--input`:

```powershell
py tools\update_wowhead_abilities.py --npc 246017 --npc https://www.wowhead.com/forever/npc=246018
py tools\update_wowhead_abilities.py --input new-npcs.txt --dry-run
```

Successful imports are cached in `Database\wowhead_abilities.json` and written to the generated `Database\wowheadAbilities.lua`. The generated file is loaded by the addon and is separate from `Abilities.lua`, so manual entries are preserved. `--dry-run` previews the import without changing either file; `--headed` opens Chromium visibly if you need to inspect or troubleshoot a page. Wowhead can change its page structure or restrict automated access (for example, return HTTP 403); the importer reports an error instead of silently recording incomplete data. It does not attempt to bypass access restrictions.

### Import saved spell pages

The [NPC abilities listing](https://www.wowhead.com/forever/spells/npc-abilities) can help find spells, but it does not identify their NPC users and may show only a subset of its results. Open a spell from the listing and save its page as HTML from your browser. If the page has a **Used by NPC** table, the importer can add those NPC-to-spell associations without overwriting existing imports or manual abilities:

```powershell
py tools\update_wowhead_abilities.py --spell-html "C:\path\to\saved-spell.htm" --dry-run
py tools\update_wowhead_abilities.py --spell-html "C:\path\to\saved-spell.htm"
```

`--spell-html` also accepts a folder of saved spell pages or can be repeated. Pages without a usable **Used by NPC** table and tables marked as truncated are rejected; save only pages whose data you have permission to reuse. Saved spell pages do not require Playwright or network access. The listing itself is not a spell page and cannot be imported with this option.

### Import an NPC scraper export

To merge a JSON export containing `npcs`, each with an `id`, `ability_count`, `abilities`, and optional `gatherer_data`, run:

```powershell
py tools\update_wowhead_abilities.py --npc-json "C:\path\to\wow_forever_npcs.json" --dry-run
py tools\update_wowhead_abilities.py --npc-json "C:\path\to\wow_forever_npcs.json"
```

The importer preserves existing abilities, skips Dazed, and adds available spell schools, icons, and descriptions as fallbacks when existing data or the game client cannot provide them. Descriptions containing unresolved spell references are skipped. Empty NPC records do not remove existing abilities. NPC names are not needed by the addon: it matches NPCs by ID and uses the game client's name.


## Debug

- Use `/fna status`, `/fna debug`, `/fna on`, `/fna off`, or `/fna toggle` to check and control tooltip output.
- `/fna status` reports whether the core and tooltip hook loaded.
- `/fna debug` adds the hovered NPC ID and catalog counts to its tooltip. The setting is saved between sessions.
