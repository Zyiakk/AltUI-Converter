import os, shutil, tempfile, unittest
from altui_tool import detect, fixtures
from altui_tool.i18n import tr


class Detect(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)

    def p(self, name):
        return os.path.join(self.d, name)

    def test_body(self):
        r = detect.detect(fixtures.body_pak(self.p("SlimBody_P.pak")))
        self.assertEqual((r.kind, r.blocking), ("body", False))

    def test_idle(self):
        r = detect.detect(fixtures.idle_pak(self.p("Idle_P.pak")))
        self.assertEqual((r.kind, r.blocking), ("idle", False))

    def test_idle_with_dependency_blocks(self):
        r = detect.detect(fixtures.idle_dep_pak(self.p("Idle_P.pak")))
        self.assertEqual((r.kind, r.blocking), ("idle", True))
        self.assertIn("imports other packages", r.message)

    def test_walk(self):
        r = detect.detect(fixtures.walk_pak(self.p("Strut_P.pak")))
        self.assertEqual((r.kind, r.blocking), ("walk", False))

    def test_walk_converted_is_recognised(self):
        from altui_tool import jobs
        res = jobs.execute(jobs.Job("walk", fixtures.walk_pak(self.p("W_P.pak")), "Done", "Done", self.p("out"),
                                    altui_pak=fixtures.altui_pak(self.p("AltUI.pak")), check_curves=False))
        self.assertTrue(res.ok, res.summary)
        r = detect.detect(res.pak)
        self.assertEqual((r.kind, r.blocking), ("walk", True))

    def test_weapon_skin(self):
        r = detect.detect(fixtures.weapon_skin_pak(self.p("ump.pak")))
        self.assertEqual((r.kind, r.weapon, r.parts, r.blocking), ("weapon", "UMP45", ("skin",), False))
        self.assertFalse(r.needs_game_pak)

    def test_weapon_unknown_asks_for_the_weapon(self):
        r = detect.detect(fixtures.weapon_unknown_pak(self.p("knife.pak")))
        self.assertEqual((r.kind, r.weapon, r.blocking), ("weapon", None, False))
        self.assertEqual(r.message, tr("detect.pick_weapon"))

    def test_weapon_refused_by_the_converter_blocks(self):
        r = detect.detect(fixtures.weapon_normal_only_pak(self.p("normal.pak")))
        self.assertEqual((r.kind, r.blocking), ("weapon", True))
        self.assertIn("base colour", r.message)

    def test_unknown(self):
        r = detect.detect(fixtures.other_pak(self.p("other.pak")))
        self.assertEqual((r.kind, r.blocking), ("unknown", False))
        self.assertIn("/Game/Project/Something/Else", r.message)

    def test_garbage(self):
        with open(self.p("bad.pak"), "wb") as f:
            f.write(b"not a pak" * 50)
        r = detect.detect(self.p("bad.pak"))
        self.assertEqual((r.kind, r.blocking, r.message), ("unknown", True, tr("detect.unreadable")))

    def test_converted_paks_are_recognised(self):   # an AltUI pak dropped again: say so instead of "no weapon textures …"
        from altui_tool import jobs
        out = self.p("out")
        cases = (("body", fixtures.body_pak(self.p("B_P.pak")), {}),
                 ("weapon", fixtures.weapon_skin_pak(self.p("ump.pak")), {}),
                 ("idle", fixtures.idle_pak(self.p("I_P.pak")), {"altui_pak": fixtures.altui_pak(self.p("AltUI.pak"))}))
        for kind, src, kw in cases:
            res = jobs.execute(jobs.Job(kind, src, "Done", "Done", out, **kw))
            self.assertTrue(res.ok, res.summary)
            r = detect.detect(res.pak)
            self.assertEqual((r.kind, r.blocking), (kind, True))
            self.assertEqual(r.message, tr("detect.converted", kind=tr("kind." + kind)))

    def test_converted_needs_one_prefixed_folder(self):
        self.assertEqual(detect.converted(["/Game/Mod/Body_Thicc/Female", "/Game/Mod/Body_Thicc/Mod_BodyShape"]), "body")
        self.assertEqual(detect.converted(["/Game/Mod/WeaponAltUI_X/Mod_WeaponSkin"]), "weapon")
        self.assertIsNone(detect.converted(["/Game/Mod/Ankle/Mod_Clothes"]))                        # a clothes mod
        self.assertIsNone(detect.converted(["/Game/Mod/Body_X/A", "/Game/Mod/Other/B"]))            # two folders
        self.assertIsNone(detect.converted(["/Game/Mod/Body_X/A", "/Game/Project/Character/Jodi/Body/Female"]))
        self.assertIsNone(detect.converted([]))


@unittest.skipUnless(detect.SKINS, "converters without own skins")
class DropRoles(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)

    def p(self, n):
        return os.path.join(self.d, n)

    def test_body_and_skin_paks(self):
        b = fixtures.body_pak(self.p("B_P.pak")); s1 = fixtures.skin_pak(self.p("S1.pak"), ["skin_hye"]); s2 = fixtures.skin_pak(self.p("S2.pak"), ["skin_sky"])
        self.assertEqual(detect.drop_roles([s1, b, s2]), (b, [s1, s2]))

    def test_two_bodies_refused(self):
        b1 = fixtures.body_pak(self.p("B1.pak")); b2 = fixtures.body_pak(self.p("B2.pak"))
        with self.assertRaises(ValueError) as e:
            detect.drop_roles([b1, b2])
        self.assertEqual(str(e.exception), tr("drop.two_bodies", names="B1.pak, B2.pak"))

    def test_other_pak_refused(self):
        b = fixtures.body_pak(self.p("B.pak")); o = fixtures.other_pak(self.p("O.pak"))
        with self.assertRaises(ValueError) as e:
            detect.drop_roles([b, o])
        self.assertEqual(str(e.exception), tr("drop.not_skins", names="O.pak"))

    def test_only_skin_paks_say_no_body(self):
        s1 = fixtures.skin_pak(self.p("S1.pak"), ["skin_hye"]); s2 = fixtures.skin_pak(self.p("S2.pak"), ["skin_sky"])
        with self.assertRaises(ValueError) as e:
            detect.drop_roles([s1, s2])
        self.assertEqual(str(e.exception), tr("drop.no_body")); self.assertNotIn("-", tr("drop.no_body").split(": ")[-1])

    def test_zip_with_skin_paks_says_zip_alone(self):
        s1 = fixtures.skin_pak(self.p("S1.pak"), ["skin_hye"]); z = self.p("Body.zip")
        import zipfile
        with zipfile.ZipFile(z, "w") as zf: zf.writestr("a.txt", "x")
        with self.assertRaises(ValueError) as e:
            detect.drop_roles([s1, z])
        self.assertEqual(str(e.exception), tr("drop.not_skins", names="Body.zip")); self.assertIn(".zip", str(e.exception))
