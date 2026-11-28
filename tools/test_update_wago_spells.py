import contextlib
import http.server
import tempfile
import threading
import unittest
from pathlib import Path

from update_wago_spells import (
    AccessBlocked,
    BuildData,
    SchemaError,
    TABLES,
    download_table,
    ensure_tables,
    format_cast_time,
    format_range,
    load_table,
    render_lua,
    resolve_all,
)

HEADERS = {
    "SpellName": "ID,Name_lang",
    "SpellMisc": "ID,Attributes_0,Attributes_1,DifficultyID,CastingTimeIndex,DurationIndex,RangeIndex,SchoolMask,SpellIconFileDataID,SpellID",
    "SpellCategories": "ID,Category,DefenseType,DispelType,Mechanic,PreventionType,StartRecoveryCategory,ChargeCategory,SpellID",
    "SpellCastTimes": "ID,Base,PerLevel,Minimum",
    "SpellRange": "ID,DisplayName_lang,DisplayNameShort_lang,Flags,RangeMin_0,RangeMin_1,RangeMax_0,RangeMax_1",
}

# spell 100: instant melee Physical bleed          spell 200: 2.5s, 30yd, Fire, Magic dispel
# spell 300: channeled, 5-30yd, Arcane             spell 400: 500ms self-range, Shadow, Curse, stun
FIXTURE = {
    "SpellName": ["100,Rend", '200,"Fire, ""Bolt"""', "300,Drain", "400,Hex"],
    "SpellMisc": [
        "1,0,0,0,0,0,2,1,111,100",
        "2,0,0,0,3,0,4,4,222,200",
        "3,0,64,0,0,5,5,64,333,300",
        "4,0,0,0,2,0,0,32,444,400",
        "5,0,0,2,9,0,4,4,222,200",  # heroic row for 200 must not override the normal one
    ],
    "SpellCategories": ["1,0,0,0,15,0,0,0,100", "2,0,0,1,0,0,0,0,200", "3,0,0,0,0,0,0,0,300", "4,0,0,2,12,0,0,0,400"],
    "SpellCastTimes": ["2,500,0,0", "3,2500,0,0"],
    "SpellRange": ["2,Melee Range,Melee,1,0,0,5,5", "4,Long Range,Long,0,0,0,30,30", "5,Ranged,Ranged,2,5,5,30,30"],
}


def write_fixture(cache: Path, build: str, overrides: dict | None = None) -> None:
    folder = cache / build
    folder.mkdir(parents=True, exist_ok=True)
    for table in TABLES:
        rows = (overrides or {}).get(table, FIXTURE[table])
        (folder / f"{table}.csv").write_text("\n".join([HEADERS[table], *rows]) + "\n", encoding="utf-8")


class FormatTests(unittest.TestCase):
    def test_range_formats_match_bundled_strings(self):
        self.assertEqual(format_range(0, 30), "30 yards ")
        self.assertEqual(format_range(0, 0), "0 yards ")
        self.assertEqual(format_range(5, 30), "5 - 30 yards ")
        self.assertEqual(format_range(0, 5.0), "5 yards ")

    def test_cast_time_formats_match_bundled_strings(self):
        self.assertEqual(format_cast_time(0, False), "Instant")
        self.assertEqual(format_cast_time(500, False), "500 milliseconds")
        self.assertEqual(format_cast_time(1000, False), "1 second")
        self.assertEqual(format_cast_time(1500, False), "1.5 seconds")
        self.assertEqual(format_cast_time(3000, False), "3 seconds")
        self.assertEqual(format_cast_time(0, True), "Channeled")


class LookupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name)
        write_fixture(self.cache, "1.0.0.1")
        self.build = BuildData.load("1.0.0.1", self.cache)

    def tearDown(self):
        self.tmp.cleanup()

    def test_instant_melee_bleed(self):
        r = self.build.lookup(100)
        self.assertEqual((r["name"], r["school"], r["range"], r["cast_time"]), ("Rend", 1, "5 yards ", "Instant"))
        self.assertEqual((r["dispel_type"], r["mechanic"]), (None, "Bleeding"))

    def test_normal_difficulty_wins_and_csv_quoting_survives(self):
        r = self.build.lookup(200)
        self.assertEqual(r["name"], 'Fire, "Bolt"')
        self.assertEqual((r["cast_time"], r["range"], r["school"], r["dispel_type"]), ("2.5 seconds", "30 yards ", 4, "Magic"))

    def test_channeled_and_ranged_band(self):
        r = self.build.lookup(300)
        self.assertEqual((r["cast_time"], r["range"], r["school"]), ("Channeled", "5 - 30 yards ", 64))

    def test_self_range_milliseconds_curse_stun(self):
        r = self.build.lookup(400)
        self.assertEqual((r["range"], r["cast_time"], r["dispel_type"], r["mechanic"]), ("0 yards ", "500 milliseconds", "Curse", "Stunned"))

    def test_unknown_spell_is_none(self):
        self.assertIsNone(self.build.lookup(999))

    def test_priority_order_and_no_field_mixing(self):
        write_fixture(self.cache, "2.0.0.2", {
            "SpellName": ["100,Rend (TBC)", "999,Only In TBC"],
            "SpellMisc": ["1,0,0,0,0,0,2,16,111,100", "9,0,0,0,0,0,0,8,999,999"],
        })
        newer = BuildData.load("2.0.0.2", self.cache)
        records, unresolved = resolve_all([100, 999, 12345], [self.build, newer])
        self.assertEqual(records[100]["build"], "1.0.0.1")   # first build wins
        self.assertEqual(records[100]["school"], 1)
        self.assertEqual(records[999]["build"], "2.0.0.2")   # fallback build
        self.assertEqual(unresolved, [12345])

    def test_schema_error_lists_headers(self):
        write_fixture(self.cache, "3.0.0.3")
        path = self.cache / "3.0.0.3" / "SpellMisc.csv"
        path.write_text("ID,Wrong\n1,2\n", encoding="utf-8")
        with self.assertRaises(SchemaError) as ctx:
            load_table(path, "SpellMisc")
        self.assertIn("Headers present: ID, Wrong", str(ctx.exception))


class LuaOutputTests(unittest.TestCase):
    def test_generated_lua_adds_only_missing_entries(self):
        try:
            from lupa import LuaRuntime
        except ImportError:
            self.skipTest("lupa not installed")
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            write_fixture(cache, "1.0.0.1")
            records, _ = resolve_all([100, 200, 300, 400], [BuildData.load("1.0.0.1", cache)])
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(
            'ForeverNPCAbilitiesSpellData = { en = { [100] = { name = "Curated Rend", range = "5 yards " } } }\n'
            "ForeverNPCAbilitiesSpellSchools = { [100] = 1 }"
        )
        lua.execute(render_lua(records, ["1.0.0.1"]))
        self.assertEqual(lua.eval("ForeverNPCAbilitiesSpellData.en[100].name"), "Curated Rend")  # not overwritten
        self.assertEqual(lua.eval("ForeverNPCAbilitiesSpellData.en[200].name"), 'Fire, "Bolt"')
        self.assertEqual(lua.eval("ForeverNPCAbilitiesSpellData.en[200].cast_time"), "2.5 seconds")
        self.assertEqual(lua.eval("ForeverNPCAbilitiesSpellSchools[300]"), 64)
        self.assertEqual(lua.eval("ForeverNPCAbilitiesSpellSchools[100]"), 1)
        self.assertIsNone(lua.eval("ForeverNPCAbilitiesSpellData.en[200].description"))  # runtime API fills it

    def test_generated_lua_is_safe_when_tables_are_absent(self):
        try:
            from lupa import LuaRuntime
        except ImportError:
            self.skipTest("lupa not installed")
        LuaRuntime().execute(render_lua({1: {"name": "X", "school": 4, "range": None, "cast_time": None,
                                             "dispel_type": None, "mechanic": None, "build": "b"}}, ["b"]))


class _Handler(http.server.BaseHTTPRequestHandler):
    mode = "ok"
    hits: list[str] = []

    def do_GET(self):  # noqa: N802
        _Handler.hits.append(self.path)
        if _Handler.mode == "blocked":
            self.send_response(403); self.end_headers(); return
        if _Handler.mode == "html":
            body = b"<html>challenge</html>"
        else:
            table = self.path.split("/")[2]
            body = (HEADERS[table] + "\n" + "\n".join(FIXTURE[table]) + "\n").encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@contextlib.contextmanager
def local_server(mode: str):
    _Handler.mode, _Handler.hits = mode, []
    server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/db2/{{table}}/csv?version={{build}}"
    finally:
        server.shutdown()
        server.server_close()


class DownloadTests(unittest.TestCase):
    def test_downloads_once_then_uses_cache(self):
        with tempfile.TemporaryDirectory() as tmp, local_server("ok") as template:
            cache = Path(tmp)
            ensure_tables(["1.0.0.1"], cache, template, offline=False, refresh=False, delay=0)
            self.assertEqual(len(_Handler.hits), len(TABLES))
            ensure_tables(["1.0.0.1"], cache, template, offline=False, refresh=False, delay=0)
            self.assertEqual(len(_Handler.hits), len(TABLES))  # cached: no new requests
            self.assertEqual(BuildData.load("1.0.0.1", cache).lookup(100)["name"], "Rend")

    def test_403_stops_immediately_with_manual_instructions(self):
        with tempfile.TemporaryDirectory() as tmp, local_server("blocked") as template:
            with self.assertRaises(RuntimeError) as ctx:
                ensure_tables(["1.0.0.1"], Path(tmp), template, offline=False, refresh=False, delay=0)
            self.assertEqual(len(_Handler.hits), 1)  # no retries, no further tables
            self.assertIn("--offline", str(ctx.exception))

    def test_html_response_is_rejected_not_cached(self):
        with tempfile.TemporaryDirectory() as tmp, local_server("html") as template:
            dest = Path(tmp) / "x.csv"
            with self.assertRaises(RuntimeError):
                download_table(template.format(table="SpellName", build="b"), dest)
            self.assertFalse(dest.exists())

    def test_offline_lists_every_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError) as ctx:
                ensure_tables(["1.0.0.1"], Path(tmp), "http://x/{table}?v={build}", offline=True, refresh=False, delay=0)
            for table in TABLES:
                self.assertIn(table, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
