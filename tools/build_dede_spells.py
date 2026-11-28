"""Build Database/Abilities/deDE.lua from Wago.Tools DB2 exports of the Forever client.

Usage:
    py tools/build_dede_spells.py <csv-dir>

<csv-dir> must contain (build 1.60.1.71037 or newer, product wowf):
    SpellName_deDE.csv, Spell_deDE.csv, Spell_enUS.csv   (?locale=deDE / enUS)
    SpellEffect.csv, SpellMisc.csv, SpellDuration.csv, SpellRadius.csv,
    SpellRange.csv, SpellAuraOptions.csv
Download: https://wago.tools/db2/<Table>/csv?build=<version>[&locale=deDE]

German descriptions use the client's raw text with $-tokens. Values are taken
from the already resolved English description in enUS.lua (the English raw text
is matched against it token by token); tokens that cannot be matched that way
are resolved from the spell tables. Descriptions that still contain tokens are
left out, so the addon falls back to the client's own description.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else None

TOKEN_RE = re.compile(
    r"\$\{[^}]*\}(?:\.\d+)?"                 # ${expr}
    r"|\$[lLgG][^:;$]*:[^;$]*;"              # $lsing:plur; / $gmale:female;
    r"|\$<\w+>"                              # $<var>
    r"|\$[*/][\d.]+;\d*[a-zA-Z]\d*"          # $*0.1;s1  $/10;s1
    r"|\$\?[^\[]*\[[^\]]*\]\[[^\]]*\]"       # $?cond[a][b]
    r"|\$\d*[a-zA-Z]\d*"                     # $s1 $d $12345s1 $o2
)


def load(name, key="ID", multi=False):
    with open(CSV_DIR / name, encoding="utf-8") as fh:
        rows = csv.DictReader(fh)
        if not multi:
            return {int(r[key]): r for r in rows}
        out = {}
        for r in rows:
            out.setdefault(int(r[key]), []).append(r)
        return out


def norm_ws(text):
    return re.sub(r"\s+", " ", text.replace("\r", "")).strip()


def german_number(text):
    return re.sub(r"(\d)\.(\d)", r"\1,\2", text)


def eval_brackets(text):
    """[19 * ( 1 ) ] -> 19 (formula leftovers in the English data)."""
    def rep(m):
        expr = m.group(1)
        try:
            val = eval(expr, {"__builtins__": {}}, {})
        except Exception:
            return m.group(0)
        return Resolver.fmt_num(val)
    return re.sub(r"\[([\d\s*+\-/().]+)\]", rep, text)


def germanize_value(value):
    v = eval_brackets(value.strip())
    v = re.sub(r"(\d) to (\d)", r"\1 bis \2", v)
    v = re.sub(r"\b(\d+(?:\.\d+)?) ?(?:sec|seconds?)\b\.?", r"\1 Sek.", v)
    v = re.sub(r"\b(\d+(?:\.\d+)?) ?(?:min|minutes?)\b\.?", r"\1 Min.", v)
    v = re.sub(r"\b(\d+(?:\.\d+)?) ?(?:hrs?|hours?)\b\.?", r"\1 Std.", v)
    v = re.sub(r"\b(\d+(?:\.\d+)?) ?(?:days?)\b\.?", r"\1 Tage", v)
    v = re.sub(r"\b(\d+(?:\.\d+)?) ?(?:yards?|yds?)\b", r"\1 Meter", v)
    return german_number(v)


class Resolver:
    def __init__(self):
        self.effects = {}
        for r in load("SpellEffect.csv", multi=False).values():
            if r["DifficultyID"] != "0":
                continue
            self.effects.setdefault(int(r["SpellID"]), {})[int(r["EffectIndex"]) + 1] = r
        self.misc = {}
        for r in load("SpellMisc.csv").values():
            if r["DifficultyID"] == "0":
                self.misc[int(r["SpellID"])] = r
        self.duration = load("SpellDuration.csv")
        self.radius = load("SpellRadius.csv")
        self.range = load("SpellRange.csv")
        self.aura = {}
        for r in load("SpellAuraOptions.csv").values():
            if r["DifficultyID"] == "0":
                self.aura[int(r["SpellID"])] = r

    def base(self, spell, idx):
        eff = self.effects.get(spell, {}).get(idx)
        if not eff:
            return None
        return float(eff["EffectBasePointsF"])

    def dur_ms(self, spell):
        misc = self.misc.get(spell)
        if not misc or misc["DurationIndex"] == "0":
            return None
        d = self.duration.get(int(misc["DurationIndex"]))
        return int(d["Duration"]) if d else None

    @staticmethod
    def fmt_num(x):
        x = abs(x)
        return str(int(round(x))) if abs(x - round(x)) < 1e-6 else f"{x:.1f}".rstrip("0").rstrip(".")

    @staticmethod
    def fmt_time(ms):
        s = ms / 1000
        if s >= 3600 and s % 3600 == 0:
            return f"{int(s // 3600)} Std."
        if s >= 60 and s % 60 == 0:
            return f"{int(s // 60)} Min."
        return f"{Resolver.fmt_num(s)} Sek."

    def expression(self, tok, spell):
        """${$m1*$<frostdamage>} / ${$1279985m1*4}: evaluate with spell-power terms as 0/1."""
        m = re.fullmatch(r"\$\{(.*)\}(?:\.(\d+))?", tok)
        if not m:
            return None
        expr = re.sub(r"\$<\w+>", "1", m.group(1))
        expr = re.sub(r"\$(?:SP\w*|AP|RAP|PL|pl)\b", "0", expr)

        def val(mm):
            v = self.token(mm.group(0), spell, raw=True)
            return "(%s)" % v if v is not None else "None"
        expr = re.sub(r"\$(\d*)([a-zA-Z])(\d?)", val, expr)
        if "None" in expr or "$" in expr:
            return None
        try:
            result = eval(expr, {"__builtins__": {}}, {})
        except Exception:
            return None
        return self.fmt_num(result)

    def token(self, tok, spell, raw=False):
        if tok.startswith("${"):
            return self.expression(tok, spell)
        m = re.fullmatch(r"\$(\d*)([a-zA-Z])(\d?)", tok)
        if not m:
            return None
        ref, kind, idx = m.groups()
        sid = int(ref) if ref else spell
        idx = int(idx) if idx else 1
        k = kind.lower()
        if k in ("s", "m", "w"):
            b = self.base(sid, idx)
            if b is None:
                return None
            return repr(abs(b)) if raw else self.fmt_num(b)
        if k == "d":
            ms = self.dur_ms(sid)
            if ms is None or ms < 0:
                return None
            return repr(ms / 1000) if raw else self.fmt_time(ms)
        if k == "t":
            eff = self.effects.get(sid, {}).get(idx)
            if not eff or eff["EffectAuraPeriod"] == "0":
                return None
            return self.fmt_num(int(eff["EffectAuraPeriod"]) / 1000)
        if k == "o":
            eff = self.effects.get(sid, {}).get(idx)
            ms = self.dur_ms(sid)
            if not eff or not ms or eff["EffectAuraPeriod"] == "0":
                return None
            ticks = ms // int(eff["EffectAuraPeriod"])
            return self.fmt_num(float(eff["EffectBasePointsF"]) * ticks)
        if k == "a":
            eff = self.effects.get(sid, {}).get(idx)
            if not eff:
                return None
            r = self.radius.get(int(eff["EffectRadiusIndex_0"]))
            return self.fmt_num(float(r["Radius"])) if r else None
        if k == "r":
            misc = self.misc.get(sid)
            r = misc and self.range.get(int(misc["RangeIndex"]))
            return self.fmt_num(float(r["RangeMax_0"])) if r else None
        if k == "h":
            a = self.aura.get(sid)
            return a["ProcChance"] if a else None
        if k == "n":
            a = self.aura.get(sid)
            return a["ProcCharges"] if a else None
        if k == "u":
            a = self.aura.get(sid)
            return a["CumulativeAura"] if a else None
        if k == "x":
            eff = self.effects.get(sid, {}).get(idx)
            return eff["EffectChainTargets"] if eff else None
        return None


def strip_conditionals(text):
    """$?s123[with talent][without] -> without (NPCs have no player talents)."""
    while True:
        m = re.search(r"\$\?[!a-zA-Z0-9&|]*\[", text)
        if not m:
            return text
        branches, i = [], m.end() - 1
        while i < len(text) and text[i] == "[" and len(branches) < 2:
            depth, j = 0, i
            while j < len(text):
                depth += {"[": 1, "]": -1}.get(text[j], 0)
                if depth == 0:
                    break
                j += 1
            branches.append(text[i + 1 : j])
            i = j + 1
        text = text[: m.start()] + (branches[-1] if len(branches) == 2 else "") + text[i:]


def grammar(text):
    """Resolve $lsingular:plural; by the preceding number and $gmale:female; to male."""
    def lrep(m):
        before = text[: m.start()]
        num = re.findall(r"(\d+(?:,\d+)?)\D*$", before)
        singular = num and num[-1] == "1"
        return m.group(1) if singular else m.group(2)
    text = text.replace("$%", "%")
    text = re.sub(r"\$[lL|]([^:;$]*):([^;$]*);", lrep, text)
    text = re.sub(r"\$[gG]([^:;$]*):([^;$]*);", lambda m: m.group(1), text)
    return text


def align(en_raw, en_res):
    """Map each token of the English raw text to its value in the resolved text."""
    en_raw, en_res = norm_ws(en_raw), norm_ws(en_res)
    parts, tokens, pos = [], [], 0
    for m in TOKEN_RE.finditer(en_raw):
        lit = en_raw[pos : m.start()]
        parts.append(re.escape(lit).replace(r"\ ", r"\s*"))
        parts.append("(.+?)")
        tokens.append(m.group(0))
        pos = m.end()
    parts.append(re.escape(en_raw[pos:]).replace(r"\ ", r"\s*"))
    if not tokens:
        return {}
    m = re.fullmatch("".join(parts), en_res, re.S)
    if not m:
        return None
    values = {}
    for tok, val in zip(tokens, m.groups()):
        values.setdefault(tok, val)
    return values


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def main():
    if not CSV_DIR:
        sys.exit(__doc__)
    names = load("SpellName_deDE.csv")
    de = load("Spell_deDE.csv")
    en = load("Spell_enUS.csv")
    res = Resolver()

    en_lua = (ROOT / "Database/Abilities/enUS.lua").read_text(encoding="utf-8")
    en_desc = {}
    ids = set()
    for m in re.finditer(r'^\[(\d+)\] = \{name = "(?:[^"\\]|\\.)*", description = (nil|"((?:[^"\\]|\\.)*)")', en_lua, re.M):
        sid = int(m.group(1))
        ids.add(sid)
        if m.group(3) is not None:
            en_desc[sid] = m.group(3).replace('\\"', '"').replace("\\n", "\n")
    for path in ("Database/wowheadAbilities.lua", "Abilities.lua"):
        ids.update(int(x) for x in re.findall(r"spellID = (\d+)", (ROOT / path).read_text(encoding="utf-8")))
    wago = ROOT / "Database/wagoSpells.lua"
    if wago.exists():
        ids.update(int(x) for x in re.findall(r"^\s*add\((\d+),", wago.read_text(encoding="utf-8"), re.M))
    npcs = (ROOT / "Database/npcs.lua").read_text(encoding="utf-8")
    for block in re.findall(r"spell_ids = \{([^}]*)\}", npcs):
        ids.update(int(x) for x in re.findall(r"\d+", block))

    stats = dict(spells=0, names=0, desc=0, aligned=0, tables=0, dropped=0, no_de=0)
    out = [
        "-- Generated by tools/build_dede_spells.py from Wago.Tools Forever DB2 (deDE).",
        "if GetLocale() ~= \"deDE\" then return end",
        "",
        "_G['ForeverNPCAbilitiesSpellData']['de'] = {",
    ]
    for sid in sorted(ids):
        stats["spells"] += 1
        name = names.get(sid, {}).get("Name_lang") or None
        desc = None
        field = "Description_lang"
        de_raw = norm_ws(de.get(sid, {}).get(field) or "")
        if not de_raw:
            field = "AuraDescription_lang"
            de_raw = de.get(sid, {}).get(field) or ""
            de_raw = "\n".join(norm_ws(line) for line in de_raw.replace("\r", "").split("\n") if line.strip())
        if not de_raw and sid in en_desc:
            taught = re.fullmatch(r"Teaches (?:you how to craft an? )?(.+?)\.?", en_desc[sid])
            trig = [e["EffectTriggerSpell"] for e in res.effects.get(sid, {}).values() if e["EffectTriggerSpell"] != "0"]
            if taught and trig and names.get(int(trig[0]), {}).get("Name_lang"):
                de_raw = "Lehrt: " + names[int(trig[0])]["Name_lang"] + "."
        if de_raw:
            values = {}
            en_raw = en.get(sid, {}).get(field) or ""
            if en_raw and sid in en_desc:
                values = align(en_raw, en_desc[sid]) or {}
                if values:
                    stats["aligned"] += 1
            text = re.sub(
                r"\$@spelldesc(\d+)",
                lambda mm: norm_ws(de.get(int(mm.group(1)), {}).get("Description_lang") or mm.group(0)),
                de_raw,
            )
            text = re.sub(
                r"\$@spellname(\d+)",
                lambda mm: names.get(int(mm.group(1)), {}).get("Name_lang") or mm.group(0),
                text,
            )
            text = grammar(strip_conditionals(text))

            def sub(m):
                tok = m.group(0)
                if tok in values:
                    return germanize_value(values[tok])
                v = res.token(tok, sid)
                if v is not None:
                    stats["tables"] += 1
                    return german_number(v)
                return tok
            text = TOKEN_RE.sub(sub, text)
            text = text.replace("Sek..", "Sek.").replace("Min..", "Min.").replace("Std..", "Std.")
            text = re.sub(r"\b(\d+(?:,\d+)?) bis \1\b", r"\1", text)
            # $d of auras without duration resolves to "until cancelled" in the English data
            text = re.sub(r"[Hh]ält until cancelled lang an", lambda mm: mm.group(0)[0] + "ält an, bis abgebrochen", text)
            text = text.replace("until cancelled lang", "bis zum Abbruch").replace("until cancelled", "bis zum Abbruch")
            if "$" in text:
                stats["dropped"] += 1
            else:
                desc = text
        elif sid in en_desc:
            stats["no_de"] += 1
        if not name and not desc:
            continue
        stats["names"] += 1 if name else 0
        stats["desc"] += 1 if desc else 0
        fields = []
        if name:
            fields.append("name = " + lua_str(name))
        if desc:
            fields.append("description = " + lua_str(desc))
        out.append(f"[{sid}] = {{{', '.join(fields)}}},")
    out.append("}")
    (ROOT / "Database/Abilities/deDE.lua").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(stats)


if __name__ == "__main__":
    main()
