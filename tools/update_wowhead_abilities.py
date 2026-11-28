#!/usr/bin/env python3
"""Import selected NPC abilities from Wowhead Forever pages.

Sources share the same output files:

  * --html PATH   Parse pages you saved yourself from a normal browser
                  (Ctrl+S). Needs no network access and no Playwright.
  * --spell-html PATH   Import NPC associations from saved spell pages.
  * --npc / --input   Load pages live with Playwright (the original mode).

Both read the abilities table that Wowhead embeds in the page as data,
instead of clicking the tab and scraping the rendered DOM.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATE = ROOT / "Database" / "wowhead_abilities.json"
DEFAULT_LUA = ROOT / "Database" / "wowheadAbilities.lua"
NPC_ID_PATTERN = re.compile(r"(?:^|/)npc[=/](\d+)(?:/|[?#]|$)", re.IGNORECASE)
SPELL_ID_PATTERN = re.compile(r"/spell=(\d+)", re.IGNORECASE)
ABILITY_COUNT_PATTERN = re.compile(r"\((\d+)\)")

# --- embedded-data extraction -------------------------------------------------
ABILITIES_LISTVIEW = re.compile(r"id:\s*\\?'abilities\\?'")
ABILITIES_LABEL = re.compile(r"Abilities\s*\((\d+)\)")
CANONICAL_NPC = re.compile(
    r"""rel=["']canonical["'][^>]*href=["'][^"']*/npc=(\d+)""", re.IGNORECASE
)
PAGE_INFO_NPC = re.compile(r"g_pageInfo\s*=\s*\{[^}]*?typeId:\s*(\d+)")
BARE_WORD = re.compile(r"[A-Za-z_]\w*")
NPC_TITLE_SUFFIX = re.compile(r" - NPC - (?:WoW )?Forever$")
SPELL_PAGE_INFO = re.compile(r"g_pageInfo\s*=\s*")
USED_BY_NPC_LISTVIEW = re.compile(r"id:\s*['\"]used-by-npc['\"]")
USED_BY_NPC_LABEL = re.compile(r"Used by NPC\s*\(([\d,]+)\)")

class DescriptionText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "br":
            self.parts.append("\n")


def clean_description(value: str) -> str | None:
    if "$" in value or re.search(r"<\d", value):
        return None
    parser = DescriptionText()
    parser.feed(value)
    text = "".join(parser.parts).strip()
    return text or None


class AccessBlocked(RuntimeError):
    """Wowhead refused the request (HTTP 403/429). Retrying will not help."""


def parse_npc_reference(value: str) -> int:
    value = value.strip()
    if value.isdigit():
        npc_id = int(value)
    else:
        match = NPC_ID_PATTERN.search(value)
        if not match:
            raise ValueError(f"Expected an NPC ID or Wowhead NPC URL, got: {value!r}")
        npc_id = int(match.group(1))
    if npc_id <= 0:
        raise ValueError(f"NPC ID must be positive, got: {value!r}")
    return npc_id


def parse_spell_links(links: Iterable[tuple[str, str]]) -> list[dict[str, int | str]]:
    abilities: list[dict[str, int | str]] = []
    seen_spell_ids: set[int] = set()
    for href, name in links:
        match = SPELL_ID_PATTERN.search(href)
        spell_name = " ".join(name.split())
        if not match or not spell_name:
            continue
        spell_id = int(match.group(1))
        if spell_id in seen_spell_ids:
            continue
        seen_spell_ids.add(spell_id)
        abilities.append({"name": spell_name, "spellID": spell_id})
    return abilities


def _read_js_array(text: str, start: int) -> list:
    """Parse the JS array literal beginning at text[start] == '['.

    Wowhead's data is almost JSON, but some objects contain bare keys such as
    ``modes:{...}``. Bare identifiers followed by ':' outside of strings are
    quoted; everything else is passed through untouched.
    """
    out: list[str] = []
    depth = 0
    in_string = False
    escaped = False
    i = start
    while i < len(text):
        char = text[i]
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
            if depth == 0:
                out.append(char)
                break
        elif char.isalpha() or char == "_":
            word = BARE_WORD.match(text, i)
            assert word is not None
            if text[word.end() : word.end() + 1] == ":":
                out.append(f'"{word.group(0)}"')
            else:
                out.append(word.group(0))
            i = word.end()
            continue
        out.append(char)
        i += 1
    else:
        raise ValueError("Unterminated abilities array")
    return json.loads("".join(out))


def parse_embedded_abilities(html: str) -> list[dict[str, int | str]] | None:
    """Return abilities from the page's embedded table, or None if absent."""
    marker = ABILITIES_LISTVIEW.search(html)
    if marker is None:
        return None
    data_at = html.find("data: [", marker.end())
    if data_at == -1:
        raise ValueError("Abilities table found but its data array is missing")
    rows = _read_js_array(html, data_at + len("data: "))

    abilities: list[dict[str, int | str]] = []
    seen: set[int] = set()
    for row in rows:
        spell_id = row.get("id") if isinstance(row, dict) else None
        name = row.get("name") if isinstance(row, dict) else None
        if not isinstance(spell_id, int) or isinstance(spell_id, bool) or spell_id <= 0:
            raise ValueError(f"Unexpected ability row: {row!r}")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Ability {spell_id} has no name")
        if spell_id in seen:
            continue
        seen.add(spell_id)
        abilities.append({"name": " ".join(name.split()), "spellID": spell_id})
    return abilities


def detect_npc_id(html: str) -> int | None:
    for pattern in (CANONICAL_NPC, PAGE_INFO_NPC):
        match = pattern.search(html)
        if match:
            return int(match.group(1))
    return None


def abilities_from_html(
    html: str, expected_npc_id: int | None = None, label: str = "page"
) -> tuple[int, list[dict[str, int | str]]]:
    """Validate a Wowhead Forever NPC page and return (npc_id, abilities)."""
    npc_id = detect_npc_id(html)
    if npc_id is None:
        raise ValueError(f"{label}: this does not look like a Wowhead NPC page")
    if expected_npc_id is not None and npc_id != expected_npc_id:
        raise ValueError(f"{label}: expected NPC {expected_npc_id} but the page is NPC {npc_id}")

    abilities = parse_embedded_abilities(html)
    label_match = ABILITIES_LABEL.search(html)
    reported = int(label_match.group(1)) if label_match else None

    if abilities is None:
        if reported:
            raise ValueError(
                f"{label}: NPC {npc_id} reports {reported} abilities but no table was found"
            )
        return npc_id, []  # genuine NPC page with no abilities tab
    if reported is not None and reported != len(abilities):
        raise ValueError(
            f"{label}: NPC {npc_id} reports {reported} abilities "
            f"but the data holds {len(abilities)}"
        )
    return npc_id, abilities


def npc_users_from_spell_html(html: str, label: str = "page") -> tuple[int, str, list[int]]:
    """Read an explicit, complete Used by NPC table from a saved spell page."""
    page_info = SPELL_PAGE_INFO.search(html)
    if page_info is None:
        raise ValueError(f"{label}: spell page information is missing")
    try:
        info, _ = json.JSONDecoder().raw_decode(html[page_info.end():])
    except json.JSONDecodeError as error:
        raise ValueError(f"{label}: invalid spell page information") from error
    if not isinstance(info, dict) or info.get("type") != 6:
        raise ValueError(f"{label}: this does not look like a Wowhead spell page")
    spell_id, name = info.get("typeId"), info.get("name")
    if not isinstance(spell_id, int) or isinstance(spell_id, bool) or spell_id <= 0:
        raise ValueError(f"{label}: invalid spell ID")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{label}: spell name is missing")
    canonical = re.search(
        r"""<link\s+rel=["']canonical["']\s+href=["']https://www\.wowhead\.com/forever/spell=(\d+)(?:[/"'?#])""",
        html, re.IGNORECASE,
    )
    if canonical is None or int(canonical.group(1)) != spell_id:
        raise ValueError(f"{label}: expected a matching Wowhead Forever spell URL")

    marker = USED_BY_NPC_LISTVIEW.search(html)
    if marker is None:
        raise ValueError(f"{label}: no Used by NPC table found")
    table_start = html.rfind("new Listview(", 0, marker.start())
    table_end = html.find("});", marker.end())
    if table_start == -1 or table_end == -1:
        raise ValueError(f"{label}: incomplete Used by NPC table")
    table = html[table_start:table_end]
    if re.search(r"_truncated\s*:\s*(?:1|true)\b", table):
        raise ValueError(f"{label}: Used by NPC table is truncated")
    data = re.search(r"\bdata\s*:\s*\[", table)
    if data is None:
        raise ValueError(f"{label}: Used by NPC data array is missing")
    rows = _read_js_array(table, data.end() - 1)
    npc_ids: list[int] = []
    seen: set[int] = set()
    for row in rows:
        npc_id = row.get("id") if isinstance(row, dict) else None
        if not isinstance(npc_id, int) or isinstance(npc_id, bool) or npc_id <= 0:
            raise ValueError(f"{label}: invalid NPC row: {row!r}")
        if npc_id not in seen:
            seen.add(npc_id)
            npc_ids.append(npc_id)
    reported = USED_BY_NPC_LABEL.search(html)
    if reported and int(reported.group(1).replace(",", "")) != len(npc_ids):
        raise ValueError(f"{label}: Used by NPC count does not match the data")
    return spell_id, " ".join(name.split()), npc_ids


def import_saved_spell_pages(
    files: list[Path], state: dict[str, list[dict[str, int | str]]]
) -> dict[str, list[dict[str, int | str]]]:
    for path in files:
        html = path.read_text(encoding="utf-8", errors="replace")
        spell_id, name, npc_ids = npc_users_from_spell_html(html, label=path.name)
        added = 0
        for npc_id in npc_ids:
            abilities = state.setdefault(str(npc_id), [])
            if not any(ability["spellID"] == spell_id for ability in abilities):
                abilities.append({"name": name, "spellID": spell_id})
                added += 1
        print(f"Spell {spell_id} ({path.name}): added {added} of {len(npc_ids)} NPC associations")
    return state


def collect_html_files(paths: Iterable[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files.extend(sorted(p for p in path.iterdir() if p.suffix.lower() in {".htm", ".html"}))
        elif path.is_file():
            files.append(path)
        else:
            raise ValueError(f"No such file or folder: {path}")
    return files


def import_saved_pages(
    files: list[Path], state: dict[str, list[dict[str, int | str]]]
) -> dict[str, list[dict[str, int | str]]]:
    for path in files:
        html = path.read_text(encoding="utf-8", errors="replace")
        npc_id, abilities = abilities_from_html(html, label=path.name)
        merge_abilities(state, npc_id, abilities)
        print(f"NPC {npc_id} ({path.name}): imported {len(abilities)} abilities")
    return state


def merge_abilities(
    state: dict[str, list[dict[str, int | str]]],
    npc_id: int,
    abilities: list[dict[str, int | str]],
) -> None:
    if not abilities:
        return
    existing = state.setdefault(str(npc_id), [])
    by_id = {ability["spellID"]: ability for ability in existing}
    for ability in abilities:
        current = by_id.get(ability["spellID"])
        if current is None:
            existing.append(ability)
            by_id[ability["spellID"]] = ability
        else:
            for key, value in ability.items():
                if key not in current:
                    current[key] = value


def import_npc_json(
    path: Path, state: dict[str, list[dict[str, int | str]]]
) -> dict[str, list[dict[str, int | str]]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read NPC export {path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("npcs"), list):
        raise ValueError(f"{path}: expected an NPC export with an npcs list")
    pending: list[tuple[int, list[dict[str, int | str]]]] = []
    seen_npcs: set[int] = set()
    skipped_descriptions = 0
    for npc in data["npcs"]:
        if not isinstance(npc, dict):
            raise ValueError(f"{path}: invalid NPC record")
        npc_id, rows, count = npc.get("id"), npc.get("abilities"), npc.get("ability_count")
        if not isinstance(npc_id, int) or isinstance(npc_id, bool) or npc_id <= 0:
            raise ValueError(f"{path}: invalid NPC ID {npc_id!r}")
        if npc_id in seen_npcs:
            raise ValueError(f"{path}: duplicate NPC {npc_id}")
        seen_npcs.add(npc_id)
        if (not isinstance(rows, list) or not isinstance(count, int)
                or isinstance(count, bool) or count != len(rows)):
            raise ValueError(f"{path}: NPC {npc_id} has an inconsistent ability count")
        gatherer = npc.get("gatherer_data", [])
        if not isinstance(gatherer, list) or not all(isinstance(group, dict) for group in gatherer):
            raise ValueError(f"{path}: NPC {npc_id} has invalid spell metadata")
        spells: dict[str, dict] = {}
        for group in gatherer:
            for key, value in group.items():
                if not isinstance(key, str) or not isinstance(value, dict):
                    raise ValueError(f"{path}: NPC {npc_id} has invalid spell metadata")
                if key in spells and spells[key] != value:
                    raise ValueError(f"{path}: NPC {npc_id} has conflicting metadata for {key}")
                spells[key] = value
        abilities: list[dict[str, int | str]] = []
        seen_spells: set[int] = set()
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"{path}: NPC {npc_id} has an invalid ability")
            spell_id, name, school = row.get("id"), row.get("name"), row.get("schools")
            if (not isinstance(spell_id, int) or isinstance(spell_id, bool) or spell_id <= 0
                    or not isinstance(name, str) or not name.strip()):
                raise ValueError(f"{path}: NPC {npc_id} has an invalid ability")
            if spell_id in seen_spells:
                raise ValueError(f"{path}: NPC {npc_id} repeats spell {spell_id}")
            seen_spells.add(spell_id)
            if spell_id == 1604 or name.strip().casefold() == "dazed":
                continue
            ability: dict[str, int | str] = {"name": " ".join(name.split()), "spellID": spell_id}
            if school is not None:
                if not isinstance(school, int) or isinstance(school, bool) or not 1 <= school <= 127:
                    raise ValueError(f"{path}: spell {spell_id} has invalid school mask")
                ability["schoolMask"] = school
            metadata = spells.get(str(spell_id), {})
            description, icon = metadata.get("description_enus", ""), metadata.get("icon", "")
            if not isinstance(description, str) or not isinstance(icon, str):
                raise ValueError(f"{path}: spell {spell_id} has invalid description or icon")
            if description:
                cleaned = clean_description(description)
                if cleaned:
                    ability["fallbackDescription"] = cleaned
                else:
                    skipped_descriptions += 1
            if icon:
                if not re.fullmatch(r"[a-zA-Z0-9_]+", icon):
                    raise ValueError(f"{path}: spell {spell_id} has invalid icon name")
                ability["iconName"] = icon
            abilities.append(ability)
        pending.append((npc_id, abilities))
    for npc_id, abilities in pending:
        merge_abilities(state, npc_id, abilities)
    print(f"Imported {len(pending)} NPC records; skipped {skipped_descriptions} unresolved descriptions")
    return state


def load_state(path: Path) -> dict[str, list[dict[str, int | str]]]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read importer state {path}: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"Importer state must be a JSON object: {path}")

    state: dict[str, list[dict[str, int | str]]] = {}
    for npc_id, abilities in data.items():
        if not isinstance(npc_id, str) or not npc_id.isdigit() or not isinstance(abilities, list):
            raise ValueError(f"Invalid NPC entry in importer state: {npc_id!r}")
        for ability in abilities:
            if (
                not isinstance(ability, dict)
                or not isinstance(ability.get("name"), str)
                or not isinstance(ability.get("spellID"), int)
                or isinstance(ability.get("spellID"), bool)
                or ability["spellID"] <= 0
            ):
                raise ValueError(f"Invalid ability entry for NPC {npc_id}")
            for field in ("fallbackDescription", "iconName"):
                if field in ability and (not isinstance(ability[field], str) or not ability[field]):
                    raise ValueError(f"Invalid {field} for NPC {npc_id}")
            if "iconName" in ability and not re.fullmatch(r"[a-zA-Z0-9_]+", ability["iconName"]):
                raise ValueError(f"Invalid iconName for NPC {npc_id}")
            if "schoolMask" in ability and (
                not isinstance(ability["schoolMask"], int) or isinstance(ability["schoolMask"], bool)
                or not 1 <= ability["schoolMask"] <= 127
            ):
                raise ValueError(f"Invalid schoolMask for NPC {npc_id}")
        if int(npc_id) <= 0:
            raise ValueError(f"Invalid NPC ID in importer state: {npc_id}")
        state[npc_id] = abilities
    return state


def lua_quote(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def render_lua(state: dict[str, list[dict[str, int | str]]]) -> str:
    lines = [
        "local _, addon = ...",
        "",
        "-- Generated by tools/update_wowhead_abilities.py.",
        "local function addAbilities(npcID, abilities)",
        "    local existing = addon.Abilities[npcID]",
        "    if not existing then",
        "        addon.Abilities[npcID] = abilities",
        "        return",
        "    end",
        "    for _, ability in ipairs(abilities) do",
        "        existing[#existing + 1] = ability",
        "    end",
        "end",
        "",
    ]
    for npc_id in sorted(state, key=int):
        abilities = state[npc_id]
        if not abilities:
            continue
        lines.append(f"addAbilities({npc_id}, {{")
        for ability in abilities:
            extra = ""
            for field in ("fallbackDescription", "iconName"):
                if field in ability:
                    extra += f", {field} = {lua_quote(str(ability[field]))}"
            if "schoolMask" in ability:
                extra += f", schoolMask = {int(ability['schoolMask'])}"
            lines.append(
                f"    {{ name = {lua_quote(str(ability['name']))}, "
                f"spellID = {int(ability['spellID'])}{extra} }},"
            )
        lines.extend(["})", ""])
    return "\n".join(lines)


def read_input_file(path: Path) -> list[str]:
    try:
        return [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
    except OSError as error:
        raise ValueError(f"Could not read input file {path}: {error}") from error


async def scrape_npc(page, npc_id: int) -> list[dict[str, int | str]]:
    url = f"https://www.wowhead.com/forever/npc={npc_id}"
    response = await page.goto(url, wait_until="domcontentloaded", timeout=45_000)
    if response is not None and response.status in (403, 429):
        raise AccessBlocked(
            f"Wowhead refused the request (HTTP {response.status}) for NPC {npc_id}. "
            "Retrying will not help; stopping. Save the page from your own browser "
            "and import it with --html instead."
        )
    if response is not None and response.status >= 400:
        raise RuntimeError(f"Wowhead returned HTTP {response.status} for NPC {npc_id}")

    reject_button = page.get_by_role("button", name="Reject All", exact=True)
    if await reject_button.count() and await reject_button.is_visible():
        await reject_button.click(force=True)

    # Preferred: read the table Wowhead embeds in the page.
    _, abilities = abilities_from_html(await page.content(), expected_npc_id=npc_id,
                                       label=f"NPC {npc_id}")
    return abilities


async def import_abilities(
    npc_ids: list[int], state: dict[str, list[dict[str, int | str]]], headed: bool,
    delay: float, save=None,
) -> dict[str, list[dict[str, int | str]]]:
    try:
        from playwright.async_api import async_playwright
    except ImportError as error:
        raise RuntimeError(
            "Playwright is missing. Install it with "
            "`py -m pip install -r tools\\requirements.txt` and "
            "`py -m playwright install chromium`."
        ) from error

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not headed)
        page = await browser.new_page()
        try:
            for index, npc_id in enumerate(npc_ids):
                abilities = await scrape_npc(page, npc_id)
                merge_abilities(state, npc_id, abilities)
                print(f"NPC {npc_id}: imported {len(abilities)} abilities")
                if save is not None:
                    save(state)  # keep progress even if a later NPC fails
                if index + 1 < len(npc_ids):
                    await asyncio.sleep(delay)
        finally:
            await browser.close()
    return state


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(content, encoding="utf-8", newline="\n")
    temporary_path.replace(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Import NPC abilities from Wowhead Forever NPC or saved spell pages."
    )
    parser.add_argument(
        "--npc",
        action="append",
        default=[],
        metavar="ID_OR_URL",
        help="NPC ID or Wowhead Forever NPC URL to load live; repeat for multiple NPCs",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Text file with one NPC ID or Wowhead NPC URL per line (live mode)",
    )
    parser.add_argument(
        "--html",
        action="append",
        default=[],
        type=Path,
        metavar="FILE_OR_DIR",
        help="Wowhead NPC page you saved from your browser (.htm/.html), or a folder "
        "of them; repeatable. No network access needed.",
    )
    parser.add_argument(
        "--spell-html",
        action="append",
        default=[],
        type=Path,
        metavar="FILE_OR_DIR",
        help="Saved Wowhead Forever spell page or folder of spell pages; repeatable.",
    )
    parser.add_argument("--npc-json", type=Path, help="NPC scraper JSON export to merge")
    parser.add_argument("--state-file", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--lua-file", type=Path, default=DEFAULT_LUA)
    parser.add_argument("--delay", type=float, default=1.5, help="Seconds between NPC pages")
    parser.add_argument("--headed", action="store_true", help="Show the Chromium window")
    parser.add_argument("--dry-run", action="store_true", help="Do not write state or Lua files")
    return parser


async def run(args: argparse.Namespace) -> int:
    if args.delay < 0:
        raise ValueError("--delay cannot be negative")

    raw_references = list(args.npc)
    if args.input:
        raw_references.extend(read_input_file(args.input))
    html_files = collect_html_files(args.html)
    spell_html_files = collect_html_files(args.spell_html)
    if not raw_references and not html_files and not spell_html_files and not args.npc_json:
        raise ValueError("Provide --npc-json, --html, --spell-html, --npc, or --input")

    npc_ids: list[int] = []
    for reference in raw_references:
        npc_id = parse_npc_reference(reference)
        if npc_id not in npc_ids:
            npc_ids.append(npc_id)

    state = load_state(args.state_file)

    def save(current) -> None:
        if not args.dry_run:
            write_atomic(args.state_file, json.dumps(current, ensure_ascii=False, indent=2) + "\n")
            write_atomic(args.lua_file, render_lua(current))

    try:
        if args.npc_json:
            state = import_npc_json(args.npc_json, state)
            save(state)
        if html_files:
            state = import_saved_pages(html_files, state)
            save(state)
        if spell_html_files:
            state = import_saved_spell_pages(spell_html_files, state)
            save(state)
        if npc_ids:
            state = await import_abilities(npc_ids, state, args.headed, args.delay, save)
    except AccessBlocked:
        raise
    if args.dry_run:
        print(f"Dry run: would update {args.state_file} and {args.lua_file}")
        return 0

    save(state)
    print(f"Updated {args.state_file} and {args.lua_file}")
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return asyncio.run(run(args))
    except (ValueError, RuntimeError) as error:  # AccessBlocked is a RuntimeError
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
