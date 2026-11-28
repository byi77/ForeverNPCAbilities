#!/usr/bin/env python3
"""Generate spell metadata for the addon from Wago.Tools DB2 exports.

Fills in school, range, cast time, dispel type and mechanic for the spell IDs the
Wowhead importer (or you) reference, using the same string formats as
Database/Abilities/enUS.lua. Output is additive: the generated Lua only adds
entries the bundled databases do not already have.

    py tools\\update_wago_spells.py                 # IDs from Database\\wowhead_abilities.json
    py tools\\update_wago_spells.py --spell-id 1241325 --build 1.60.1.70245
    py tools\\update_wago_spells.py --inspect       # show the CSV headers Wago returned

Each table is downloaded once per build and cached under tools\\cache\\wago\\. If a
download is refused, the script stops and prints the URLs so you can save the
CSVs from your own browser into the cache folder, then re-run with --offline.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATE = ROOT / "Database" / "wowhead_abilities.json"
DEFAULT_JSON = ROOT / "Database" / "wago_spells.json"
DEFAULT_LUA = ROOT / "Database" / "wagoSpells.lua"
DEFAULT_CACHE = ROOT / "tools" / "cache" / "wago"
EXISTING_ENUS = ROOT / "Database" / "Abilities" / "enUS.lua"
EXISTING_SCHOOLS = ROOT / "Database" / "spellSchools.lua"

# Priority order: the first build containing a spell supplies all of its fields.
# Put a newer Forever build first if Wago has one.
DEFAULT_BUILDS = ["1.60.1.70245", "2.5.6.70006"]
DEFAULT_URL = "https://wago.tools/db2/{table}/csv?version={build}"
USER_AGENT = "ForeverNPCAbilities-tools/1.0 (+https://github.com/l-zariqi/ForeverNPCAbilities)"

TABLES = ("SpellName", "SpellMisc", "SpellCategories", "SpellCastTimes", "SpellRange")

# logical name -> (accepted CSV header names, required)
SCHEMA: dict[str, dict[str, tuple[tuple[str, ...], bool]]] = {
    "SpellName": {"id": (("ID",), True), "name": (("Name_lang", "Name"), True)},
    "SpellMisc": {
        "spell": (("SpellID",), True),
        "difficulty": (("DifficultyID",), False),
        "cast": (("CastingTimeIndex",), True),
        "range": (("RangeIndex",), True),
        "school": (("SchoolMask",), True),
        "attr1": (("Attributes_1",), True),
    },
    "SpellCategories": {
        "spell": (("SpellID",), True),
        "dispel": (("DispelType",), True),
        "mechanic": (("Mechanic",), True),
    },
    "SpellCastTimes": {"id": (("ID",), True), "base": (("Base",), True)},
    "SpellRange": {
        "id": (("ID",), True),
        "min0": (("RangeMin_0",), True),
        "max0": (("RangeMax_0",), True),
        "max1": (("RangeMax_1",), False),
    },
}

# SPELL_ATTR1_CHANNELED_1 | SPELL_ATTR1_CHANNELED_2
CHANNELED_MASK = 0x4 | 0x40
# Only the values the bundled data already uses; anything else is left unset.
DISPEL_NAMES = {1: "Magic", 2: "Curse", 3: "Disease", 4: "Poison", 9: "Enrage"}
MECHANIC_NAMES = {
    1: "Charmed", 2: "Disoriented", 3: "Disarmed", 5: "Fleeing", 7: "Rooted",
    9: "Silenced", 10: "Asleep", 11: "Snared", 12: "Stunned", 13: "Frozen",
    14: "Incapacitated", 15: "Bleeding", 17: "Polymorphed", 18: "Banished",
    19: "Shielded", 20: "Shackled", 25: "Invulnerable", 26: "Interrupted", 31: "Enraged",
}


class SchemaError(ValueError):
    """A downloaded CSV does not have the columns this script expects."""


class AccessBlocked(RuntimeError):
    """The server refused the download (HTTP 403/429). Retrying will not help."""


# --- formatting (matches the strings in Database/Abilities/enUS.lua) ------------
def to_int(value: str | None, default: int = 0) -> int:
    try:
        return int(float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def to_float(value: str | None, default: float = 0.0) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def format_range(range_min: float, range_max: float) -> str:
    if range_min > 0 and range_max > range_min:
        return f"{range_min:g} - {range_max:g} yards "
    return f"{max(range_max, 0):g} yards "


def format_cast_time(base_ms: int, channeled: bool) -> str:
    if channeled:
        return "Channeled"
    if base_ms <= 0:
        return "Instant"
    if base_ms < 1000:
        return f"{base_ms} milliseconds"
    seconds = base_ms / 1000
    return f"{seconds:g} {'second' if seconds == 1 else 'seconds'}"


# --- CSV loading ---------------------------------------------------------------
def load_table(path: Path, table: str) -> list[dict[str, str]]:
    spec = SCHEMA[table]
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        columns: dict[str, str | None] = {}
        for logical, (aliases, required) in spec.items():
            found = next((alias for alias in aliases if alias in headers), None)
            if found is None and required:
                raise SchemaError(
                    f"{path}: no column {' / '.join(aliases)} for '{logical}'. "
                    f"Headers present: {', '.join(headers) or '(none)'}. "
                    "Adjust SCHEMA in this script (run with --inspect to see the headers)."
                )
            columns[logical] = found
        return [
            {logical: (row.get(actual) or "") if actual else "" for logical, actual in columns.items()}
            for row in reader
        ]


class BuildData:
    """The five DB2 tables for one game build, indexed for lookup."""

    def __init__(self, build: str, tables: dict[str, list[dict[str, str]]]) -> None:
        self.build = build
        self.names = {to_int(r["id"]): r["name"] for r in tables["SpellName"]}
        self.misc: dict[int, dict[str, str]] = {}
        for row in tables["SpellMisc"]:
            spell = to_int(row["spell"])
            current = self.misc.get(spell)
            if current is None or (to_int(current["difficulty"]) != 0 and to_int(row["difficulty"]) == 0):
                self.misc[spell] = row
        self.categories: dict[int, dict[str, str]] = {}
        for row in tables["SpellCategories"]:
            self.categories.setdefault(to_int(row["spell"]), row)
        self.cast_times = {to_int(r["id"]): to_int(r["base"]) for r in tables["SpellCastTimes"]}
        self.ranges = {
            to_int(r["id"]): (
                to_float(r["min0"]),
                to_float(r["max0"]) or to_float(r["max1"]),
            )
            for r in tables["SpellRange"]
        }

    @classmethod
    def load(cls, build: str, cache_dir: Path) -> "BuildData":
        return cls(build, {t: load_table(cache_dir / build / f"{t}.csv", t) for t in TABLES})

    def lookup(self, spell_id: int) -> dict[str, object] | None:
        misc = self.misc.get(spell_id)
        if misc is None:
            return None
        cast_index = to_int(misc["cast"])
        base = 0 if cast_index == 0 else self.cast_times.get(cast_index)
        channeled = bool(to_int(misc["attr1"]) & CHANNELED_MASK)
        range_index = to_int(misc["range"])
        if range_index == 0:
            range_text: str | None = "0 yards "
        elif range_index in self.ranges:
            range_text = format_range(*self.ranges[range_index])
        else:
            range_text = None
        categories = self.categories.get(spell_id, {})
        school = to_int(misc["school"])
        return {
            "name": self.names.get(spell_id),
            "school": school or None,
            "range": range_text,
            "cast_time": format_cast_time(base, channeled) if (base is not None or channeled) else None,
            "dispel_type": DISPEL_NAMES.get(to_int(categories.get("dispel"))),
            "mechanic": MECHANIC_NAMES.get(to_int(categories.get("mechanic"))),
            "build": self.build,
        }


def resolve_all(
    spell_ids: list[int], builds: list[BuildData]
) -> tuple[dict[int, dict[str, object]], list[int]]:
    """First build (in priority order) that has the spell wins; fields are never mixed."""
    records: dict[int, dict[str, object]] = {}
    unresolved: list[int] = []
    for spell_id in spell_ids:
        for build in builds:
            record = build.lookup(spell_id)
            if record is not None:
                records[spell_id] = record
                break
        else:
            unresolved.append(spell_id)
    return records, unresolved


# --- downloading ---------------------------------------------------------------
def table_url(template: str, table: str, build: str) -> str:
    return template.format(table=table, build=build)


def download_table(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read()
    except urllib.error.HTTPError as error:
        if error.code in (403, 429):
            raise AccessBlocked(f"HTTP {error.code} from {url}") from error
        raise RuntimeError(f"HTTP {error.code} from {url}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not reach {url}: {error.reason}") from error
    if data.lstrip()[:1] == b"<":
        raise RuntimeError(f"{url} returned HTML, not CSV (blocked, or the URL pattern changed)")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".csv.tmp")
    temporary.write_bytes(data)
    temporary.replace(destination)


def ensure_tables(builds, cache_dir: Path, template: str, offline: bool, refresh: bool, delay: float) -> None:
    missing: list[tuple[str, Path]] = []
    first_download = True
    for build in builds:
        for table in TABLES:
            destination = cache_dir / build / f"{table}.csv"
            url = table_url(template, table, build)
            if destination.exists() and not refresh:
                continue
            if offline:
                missing.append((url, destination))
                continue
            if not first_download:
                time.sleep(delay)
            first_download = False
            try:
                print(f"Downloading {table} for build {build}")
                download_table(url, destination)
            except AccessBlocked as error:
                raise RuntimeError(
                    f"{error}. Stopping; retrying will not help. Open the URL(s) in your "
                    f"browser, save each CSV as <cache>\\<build>\\<Table>.csv under {cache_dir}, "
                    f"and re-run with --offline. First blocked URL: {url}"
                ) from error
    if missing:
        listing = "\n".join(f"  {url}\n    -> {path}" for url, path in missing)
        raise RuntimeError(f"Missing cached CSV files (--offline):\n{listing}")


# --- output --------------------------------------------------------------------
def lua_quote(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\").replace('"', '\\"')
        .replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
    )
    return f'"{escaped}"'


def render_lua(records: dict[int, dict[str, object]], builds: list[str]) -> str:
    lines = [
        "-- Generated by tools/update_wago_spells.py. Do not edit.",
        f"-- Source: Wago.Tools DB2 exports, builds {', '.join(builds)} (first build with the spell wins).",
        "-- Adds metadata only for spells the bundled databases do not already contain.",
        "",
        "local spellData = ForeverNPCAbilitiesSpellData and ForeverNPCAbilitiesSpellData.en",
        "if type(spellData) == \"table\" then",
        "    local function add(id, entry)",
        "        if spellData[id] == nil then spellData[id] = entry end",
        "    end",
    ]
    for spell_id in sorted(records):
        record = records[spell_id]
        fields = [
            f"{key} = {lua_quote(str(record[key]))}"
            for key in ("name", "range", "cast_time", "dispel_type", "mechanic")
            if record.get(key)
        ]
        if fields:
            lines.append(f"    add({spell_id}, {{ {', '.join(fields)} }})")
    lines += [
        "end",
        "",
        "local schools = ForeverNPCAbilitiesSpellSchools",
        "if type(schools) == \"table\" then",
        "    local function add(id, mask)",
        "        if schools[id] == nil then schools[id] = mask end",
        "    end",
    ]
    for spell_id in sorted(records):
        school = records[spell_id].get("school")
        if isinstance(school, int):
            lines.append(f"    add({spell_id}, {school})")
    lines += ["end", ""]
    return "\n".join(lines)


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(path)


# --- validation against the data already bundled in the addon ---------------------
ENUS_ROW = re.compile(
    r"^\[(\d+)\] = \{name = (.*?), description = (.*?), mechanic = (.*?), range = (.*?), "
    r"cast_time = (.*?), cooldown = (.*?), dispel_type = (.*?)\},?$",
    re.MULTILINE,
)


def _lua_string(token: str) -> str | None:
    token = token.strip()
    return token[1:-1] if token.startswith('"') and token.endswith('"') else None


def parse_existing_enus(path: Path) -> dict[int, dict[str, str | None]]:
    text = path.read_text(encoding="utf-8")
    return {
        int(m.group(1)): {
            "mechanic": _lua_string(m.group(4)),
            "range": _lua_string(m.group(5)),
            "cast_time": _lua_string(m.group(6)),
            "dispel_type": _lua_string(m.group(8)),
        }
        for m in ENUS_ROW.finditer(text)
    }


def parse_existing_schools(path: Path) -> dict[int, int]:
    text = path.read_text(encoding="utf-8")
    return {int(a): int(b) for a, b in re.findall(r"^\s*\[(\d+)\] = (\d+)", text, re.MULTILINE)}


def validate_against_existing(builds: list[BuildData], sample: int, enus: Path, schools: Path) -> list[str]:
    existing = parse_existing_enus(enus)
    existing_schools = parse_existing_schools(schools) if schools.exists() else {}
    if not existing or sample <= 0:
        return []
    ids = sorted(existing)
    picked = ids[:: max(1, len(ids) // sample)][:sample]
    records, _ = resolve_all(picked, builds)
    lines = [f"Validation against bundled data: {len(picked)} sampled, {len(records)} found in Wago."]
    for field in ("range", "cast_time", "dispel_type", "mechanic", "school"):
        agree, examples = 0, []
        for spell_id, record in records.items():
            mine = record.get(field)
            theirs = existing_schools.get(spell_id) if field == "school" else existing[spell_id].get(field)
            if field == "school" and spell_id not in existing_schools:
                continue
            if mine == theirs:
                agree += 1
            elif len(examples) < 3:
                examples.append(f"{spell_id}: wago={mine!r} bundled={theirs!r}")
        compared = len(records) if field != "school" else sum(1 for s in records if s in existing_schools)
        percent = 100 * agree / compared if compared else 0
        lines.append(f"  {field:<12} {agree}/{compared} agree ({percent:.1f}%)")
        lines.extend(f"      e.g. {example}" for example in examples)
    return lines


# --- CLI -----------------------------------------------------------------------
def gather_spell_ids(args: argparse.Namespace) -> list[int]:
    ids: set[int] = set(args.spell_id)
    if args.spell_ids_file:
        for line in args.spell_ids_file.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                ids.add(int(line))
    if args.state_file.exists():
        state = json.loads(args.state_file.read_text(encoding="utf-8"))
        ids.update(int(a["spellID"]) for abilities in state.values() for a in abilities)
    if not ids:
        raise ValueError("No spell IDs: use --spell-id, --spell-ids-file or a populated --state-file")
    if any(i <= 0 for i in ids):
        raise ValueError("Spell IDs must be positive")
    return sorted(ids)


def inspect_tables(builds: list[str], cache_dir: Path) -> None:
    for build in builds:
        for table in TABLES:
            path = cache_dir / build / f"{table}.csv"
            if not path.exists():
                print(f"{build}/{table}: not cached")
                continue
            with path.open(encoding="utf-8-sig", newline="") as handle:
                reader = csv.reader(handle)
                header = next(reader, [])
                rows = sum(1 for _ in reader)
            print(f"{build}/{table}: {rows} rows\n    {', '.join(header)}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Generate spell metadata from Wago.Tools DB2 exports.")
    p.add_argument("--build", action="append", default=[], metavar="BUILD",
                   help=f"Game build, repeatable, highest priority first (default: {' '.join(DEFAULT_BUILDS)})")
    p.add_argument("--spell-id", action="append", default=[], type=int, metavar="ID")
    p.add_argument("--spell-ids-file", type=Path, help="Text file, one spell ID per line")
    p.add_argument("--state-file", type=Path, default=DEFAULT_STATE,
                   help="Importer state whose spell IDs are included")
    p.add_argument("--json-file", type=Path, default=DEFAULT_JSON)
    p.add_argument("--lua-file", type=Path, default=DEFAULT_LUA)
    p.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--url-template", default=DEFAULT_URL, help="Uses {table} and {build}")
    p.add_argument("--offline", action="store_true", help="Use cached CSVs only")
    p.add_argument("--refresh", action="store_true", help="Re-download even if cached")
    p.add_argument("--delay", type=float, default=2.0, help="Seconds between downloads")
    p.add_argument("--validate", type=int, default=500, metavar="N",
                   help="Compare N bundled spells against Wago to sanity-check the mapping (0 = off)")
    p.add_argument("--strict", action="store_true", help="Exit non-zero if any spell is unresolved")
    p.add_argument("--inspect", action="store_true", help="Print cached CSV headers and exit")
    p.add_argument("--dry-run", action="store_true")
    return p


def run(args: argparse.Namespace) -> int:
    builds = args.build or DEFAULT_BUILDS
    if args.inspect:
        ensure_tables(builds, args.cache_dir, args.url_template, args.offline, args.refresh, args.delay)
        inspect_tables(builds, args.cache_dir)
        return 0

    spell_ids = gather_spell_ids(args)
    ensure_tables(builds, args.cache_dir, args.url_template, args.offline, args.refresh, args.delay)
    data = [BuildData.load(build, args.cache_dir) for build in builds]
    records, unresolved = resolve_all(spell_ids, data)

    per_build = {b.build: sum(1 for r in records.values() if r["build"] == b.build) for b in data}
    print(f"Resolved {len(records)}/{len(spell_ids)} spells " + str(per_build))
    if unresolved:
        shown = ", ".join(map(str, unresolved[:30])) + (" ..." if len(unresolved) > 30 else "")
        print(f"Unresolved ({len(unresolved)}): {shown}")
        print("  These are absent from every listed build; try adding a newer --build first.")
    for line in validate_against_existing(data, args.validate, EXISTING_ENUS, EXISTING_SCHOOLS):
        print(line)

    if args.dry_run:
        print("Dry run: no files written")
    else:
        payload = {str(i): records[i] for i in sorted(records)}
        write_atomic(args.json_file, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        write_atomic(args.lua_file, render_lua(records, builds))
        print(f"Wrote {args.json_file} and {args.lua_file}")
        print("Make sure the .toc lists Database/wagoSpells.lua after Database/spellSchools.lua.")
    return 2 if (unresolved and args.strict) else 0


def main() -> int:
    args = build_parser().parse_args()
    try:
        return run(args)
    except (ValueError, RuntimeError) as error:  # SchemaError and AccessBlocked included
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
