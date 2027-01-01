# -*- coding: utf-8 -*-
"""Проверки, которым не нужен Revit: упаковка, повороты, трассы. Запуск: python -m unittest discover tests"""
import io, json, math, os, random, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PIPE = os.path.join(ROOT, "skills", "revit-pipe-modeling")
sys.path.insert(0, os.path.join(PIPE, "scripts"))
import make_dyn, offline_check

LIBS = [os.path.join(PIPE, "scripts", f) for f in ("rk_core.py", "rk_family.py", "rk_piping.py")]; CAT = os.path.join(PIPE, "assets", "example_catalog.py")
E = offline_check.load(LIBS + [CAT])


def near(a, b, t=1e-6): return all(abs(x - y) < t for x, y in zip(a, b))


class Dyn(unittest.TestCase):
    def pack(self, text, *args):
        d = tempfile.mkdtemp(); src, out = os.path.join(d, "s.py"), os.path.join(d, "Имя.dyn")
        with io.open(src, "w", encoding="utf-8") as f: f.write(text)
        code = make_dyn.main([out, src] + list(args))
        return code, (json.load(io.open(out, encoding="utf-8")) if code == 0 else None)
    def test_manual_run_and_no_coding_line(self):
        code, g = self.pack(u"# -*- coding: utf-8 -*-\nOUT = u'привет'\n", "--revit", "2021")
        self.assertEqual(code, 0); self.assertEqual(g["View"]["Dynamo"]["RunType"], "Manual"); self.assertNotIn("coding", g["Nodes"][0]["Code"]); self.assertIn(u"привет", g["Nodes"][0]["Code"])
    def test_python3_syntax_is_rejected_for_ironpython_only(self):
        for s in ("OUT = f'{1}'\n", "x: int = 1\nOUT = x\n", "a, *b = [1, 2]\nOUT = b\n"):
            self.assertEqual(self.pack(s, "--revit", "2022")[0], 1); self.assertEqual(self.pack(s, "--revit", "2025")[0], 0)
    def test_engine_follows_revit_version(self):
        for y, e in (("2021", "IronPython2"), ("2022", "IronPython2"), ("2025", "CPython3"), ("2026", "CPython3"), ("2027", "PythonNet3")):
            self.assertEqual(self.pack("OUT = 1\n", "--revit", y)[1]["Nodes"][0]["Engine"], e)
    def test_syntax_newer_than_dynamo_python(self): self.assertEqual(self.pack("match 1:\n    case _: OUT = 1\n", "--revit", "2026")[0], 1)
    def test_missing_out_is_rejected(self): self.assertEqual(self.pack("x = 1\n", "--revit", "2022")[0], 1)


class Rotation(unittest.TestCase):
    def turn(self, axis, a, v):
        c, s = math.cos(a), math.sin(a); k = E["crs"](axis, v); d = E["dot"](axis, v); return [v[i]*c + k[i]*s + axis[i]*d*(1-c) for i in range(3)]
    def frames(self):
        r = random.Random(1); ax = [[1., 0, 0], [0, 1., 0], [0, 0, 1.], [-1., 0, 0], [0, -1., 0], [0, 0, -1.]]
        for x in ax:
            for y in ax:
                if abs(E["dot"](x, y)) < .5: yield E["frame"](x, y)
        for _ in range(200): yield E["frame"]([r.uniform(-1, 1) for _ in range(3)], [r.uniform(-1, 1) for _ in range(3)])
    def test_axis_angle_restores_rotation(self):
        for M in self.frames():
            v, a = E["axis_angle"](M)
            for i in range(3): self.assertTrue(near(self.turn(v, a, E["ID"][i]), M[i], 1e-5), M)
    def test_split_is_vertical_turn_times_rest(self):
        for M in self.frames():
            Rz, B = E["split"](M); G = E["mul"](Rz, B); self.assertEqual(Rz[2], [0, 0, 1])
            for i in range(3): self.assertTrue(near(G[i], M[i]))


class Routes(unittest.TestCase):
    def route(self): return E["Route"]({50: "E50"}, {50: "T50"})
    def test_example_closes(self):
        R = E["ROUTE"]; self.assertEqual(R.check(), ([], [])); self.assertEqual((len(R.I), len(R.T), len(R.open_ok)), (8, 11, 2))
    def test_total_length_matches_axes(self):
        R = self.route(); R.run("S", u"т", 50, [(0, 0, 0), (1000, 0, 0), (1000, 2000, 0)], loose=(0, 1))
        self.assertAlmostEqual(sum(E["dist"](t[3], t[4]) for t in R.T), 3000 - 2 * 26.5)
    def test_open_end_is_found(self):
        R = self.route(); R.run("S", u"т", 50, [(0, 0, 0), (1000, 0, 0)], loose=(0,)); self.assertEqual(R.check()[0], [(u"труба", [1000, 0, 0], 50.0)])
    def test_missing_branch_is_found(self):
        R = self.route(); R.run("S", u"т", 50, [(0, 0, 0), (1000, 0, 0)], [("T50", 0, (500, 0, 0), [0, 1., 0])], loose=(0, 1)); self.assertEqual([q[0] for q in R.check()[0]], [u"деталь"])
    def test_no_room_for_pipe(self):
        R = self.route(); R.run("S", u"т", 50, [(0, 0, 0), (60, 0, 0), (60, 60, 0)], [("B50", 0, (30, 0, 0), None)], loose=(0, 1)); self.assertTrue([b for b in R.check()[1] if u"остаётся" in b])
    def test_bad_turn_and_off_axis_item(self):
        R = self.route(); R.run("S", u"т", 50, [(0, 0, 0), (1000, 0, 0), (2000, 1000, 0)], [("B50", 0, (500, 40, 0), None)], loose=(0, 1)); b = u" ".join(R.check()[1]); self.assertIn(u"не 90", b); self.assertIn(u"не на оси", b)
    def test_every_direction_closes(self):
        ax = [[1., 0, 0], [0, 1., 0], [0, 0, 1.], [-1., 0, 0], [0, -1., 0], [0, 0, -1.]]
        for u in ax:
            for v in ax:
                if abs(E["dot"](u, v)) > .5: continue
                R = self.route(); a = [0., 0, 0]; b = E["add"](a, u, 1000); c = E["add"](b, v, 1000); w = E["crs"](u, v); t = E["add"](a, u, 500)
                R.run("S", u"т", 50, [a, b, c], [("T50", 0, t, w), ("B50", 1, E["add"](b, v, 500), None)], loose=(0, 1))
                R.run("S", u"ветка", 50, [R.side(50, t, w), E["add"](t, w, 800)], loose=(1,)); self.assertEqual(R.check(), ([], []))
    def test_rotated_equipment_and_adapter(self):
        def thr(b): b.conn([0, 0, 0], [-1., 0, 0], 50); b.conn([35., 0, 0], [1., 0, 0], 25)
        E["fam"]("G", u"Переходник", "F", "Transition", thr); E["fam_box"]("M", u"Машина", 800, 600, 900, ((u"Вход", "f", 200, 300, 25, 1), (u"Верх", "t", 400, 100, 25, 2)))
        E["equip"](u"М1", "M", 5000, 5000, 180, center=(400, -300)); R = self.route()
        p, n = R.nozzle(u"М1", u"Вход", 25); self.assertTrue(near(p, [5200, 5400, 300])); self.assertTrue(near(n, [0, 1, 0]))
        s = R.adapter("G", (p, n)); self.assertTrue(near(s, [5200, 5435, 300])); R.run("S", u"т", 50, [s, (5200, 7000, 300)], loose=(1,))
        q = R.adapter("G", R.nozzle(u"М1", u"Верх", 25)); R.run("S", u"в", 50, [q, (q[0], q[1], 3000)], loose=(1,)); self.assertEqual(R.check(), ([], []))
    def test_diameter_mismatch(self):
        R = self.route(); a = R.nozzle(u"Е1", u"Выход", 32)[0]; self.assertTrue(R.bad)
    def test_english_messages(self):
        e = offline_check.load(LIBS + [CAT], "en"); R = e["Route"]({50: "E50"}, {50: "T50"})
        R.run("S", "r", 50, [(0, 0, 0), (1000, 0, 0), (2000, 1000, 0)], [("B50", 0, (500, 40, 0), None)]); R.run("S", "q", 50, [(0, 0, 500), (60, 0, 500), (60, 60, 500)], [("B50", 0, (30, 0, 500), None)])
        opened, bad = R.check(); text = " ".join(bad + [q[0] for q in opened]); self.assertIn("not 90 degrees", text); self.assertIn("mm of pipe is left", text); self.assertNotRegex(text, u"[А-Яа-я]")
    def test_svg(self):
        f = os.path.join(tempfile.mkdtemp(), "t.svg"); self.assertEqual(offline_check.main(LIBS + [CAT, "--svg", f]), 0)
        import xml.dom.minidom; xml.dom.minidom.parse(f)


if __name__ == "__main__": unittest.main()
