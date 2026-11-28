import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from update_wowhead_abilities import (
    import_saved_spell_pages,
    import_npc_json,
    merge_abilities,
    npc_users_from_spell_html,
    parse_npc_reference,
    parse_spell_links,
    render_lua,
)


def spell_page(rows='[{"id":256797}]', count=1, extra=""):
    return (
        '<link rel="canonical" href="https://www.wowhead.com/forever/spell=1305819/curse">'
        '<script>var g_pageInfo = {"type":6,"typeId":1305819,"name":"Curse of Twilight"};'
        f"new Listview({{template: 'npc', {extra} id: 'used-by-npc', data: {rows}}});"
        f'</script><div>Used by NPC ({count})</div>'
    )


class ImporterTests(unittest.TestCase):
    def test_parse_npc_id_or_url(self):
        self.assertEqual(parse_npc_reference("246017"), 246017)
        self.assertEqual(
            parse_npc_reference("https://www.wowhead.com/forever/npc=246017/unstable-sentinel"),
            246017,
        )

    def test_reject_invalid_npc_reference(self):
        for value in ("0", "https://www.wowhead.com/forever/spell=123", "npc=123abc"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_npc_reference(value)

    def test_parse_and_deduplicate_spell_links(self):
        result = parse_spell_links(
            [
                ("/forever/spell=123/example", " Example  Spell "),
                ("/forever/spell=123/example", "Example Spell"),
                ("/forever/spell=456/other", "Other"),
            ]
        )
        self.assertEqual(
            result,
            [
                {"name": "Example Spell", "spellID": 123},
                {"name": "Other", "spellID": 456},
            ],
        )

    def test_render_lua_escapes_names_and_sorts_ids(self):
        lua = render_lua(
            {
                "20": [{"name": 'A "quoted" spell', "spellID": 201}],
                "3": [{"name": "Back\\slash", "spellID": 31}],
            }
        )
        self.assertLess(lua.index("addAbilities(3,"), lua.index("addAbilities(20,"))
        self.assertIn(r'name = "A \"quoted\" spell"', lua)
        self.assertIn(r'name = "Back\\slash"', lua)

    def test_spell_page_reads_npc_associations(self):
        self.assertEqual(
            npc_users_from_spell_html(spell_page('[{"id":256797},{"id":42}]', count=2)),
            (1305819, "Curse of Twilight", [256797, 42]),
        )

    def test_spell_page_rejects_missing_truncated_or_inconsistent_tables(self):
        pages = [
            spell_page().replace("used-by-npc", "other"),
            spell_page(extra="_truncated: 1,"),
            spell_page(count=2),
            spell_page('[{"id":true}]'),
            spell_page().replace("spell=1305819", "spell=1"),
        ]
        for page in pages:
            with self.subTest(page=page), self.assertRaises(ValueError):
                npc_users_from_spell_html(page)

    def test_spell_import_merges_and_is_idempotent(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "spell.htm"
            path.write_text(spell_page(), encoding="utf-8")
            state = {"256797": [{"name": "Existing", "spellID": 1}]}
            import_saved_spell_pages([path, path], state)
        self.assertEqual(state["256797"], [
            {"name": "Existing", "spellID": 1},
            {"name": "Curse of Twilight", "spellID": 1305819},
        ])

    def test_npc_json_merges_metadata_without_overwriting_existing_data(self):
        state = {"42": [{"name": "Existing", "spellID": 123}]}
        source = {"npcs": [
            {"id": 42, "ability_count": 3, "abilities": [
                {"id": 123, "name": "Changed name", "schools": 12},
                {"id": 124, "name": "Unresolved", "schools": 32},
                {"id": 1604, "name": "Dazed", "schools": 1},
            ], "gatherer_data": [{"123": {
                "description_enus": "Hits <!--pts1-->5<!----> &amp; burns.<br />Next",
                "icon": "spell_fire_burn",
            }, "124": {"description_enus": "$spelldesc<55>", "icon": ""}}]},
            {"id": 43, "ability_count": 0, "abilities": []},
        ]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "export.json"
            path.write_text(json.dumps(source), encoding="utf-8")
            import_npc_json(path, state)
            import_npc_json(path, state)
        self.assertEqual(state, {"42": [
            {"name": "Existing", "spellID": 123, "schoolMask": 12,
             "fallbackDescription": "Hits 5 & burns.\nNext", "iconName": "spell_fire_burn"},
            {"name": "Unresolved", "spellID": 124, "schoolMask": 32},
        ]})
        lua = render_lua(state)
        self.assertIn(r'fallbackDescription = "Hits 5 & burns.\nNext"', lua)
        self.assertIn('iconName = "spell_fire_burn", schoolMask = 12', lua)
        merge_abilities(state, 42, [{"name": "Ignored", "spellID": 123}])
        self.assertIn("fallbackDescription", state["42"][0])

    def test_npc_json_rejects_bad_counts_before_changing_state(self):
        source = {"npcs": [
            {"id": 1, "ability_count": 1, "abilities": [{"id": 5, "name": "Spell"}]},
            {"id": 2, "ability_count": 1, "abilities": []},
        ]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "export.json"
            path.write_text(json.dumps(source), encoding="utf-8")
            state = {"3": [{"name": "Existing", "spellID": 9}]}
            with self.assertRaises(ValueError):
                import_npc_json(path, state)
        self.assertEqual(state, {"3": [{"name": "Existing", "spellID": 9}]})


if __name__ == "__main__":
    unittest.main()
