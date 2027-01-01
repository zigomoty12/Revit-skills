#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checks pipe routes before Revit is started: open ends, short pipes, diameters, turns other than 90 degrees.

  python offline_check.py rk_core.py rk_family.py rk_piping.py catalog.py --svg route.svg --lang en

Revit is replaced with stubs, so this verifies the calculation, not the Revit API calls.
The last file must create a Route object named ROUTE (or pass --route). Messages: --lang ru (default) or en.
"""
import argparse, ast, builtins, html, math, os, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_dyn import bundle, check


class Any(type):
    def __getattr__(cls, k):
        if k.startswith("__"): raise AttributeError(k)
        return cls


class Stub(metaclass=Any):
    """answers any access with itself"""
    def __init__(self, *a, **k): pass
    def __call__(self, *a, **k): return Stub()
    def __getattr__(self, k):
        if k.startswith("__"): raise AttributeError(k)
        return Stub()


def load(paths, lang="ru"):
    code = bundle(paths); bad = [b for b in check(code, "IronPython2") if "OUT" not in b]
    if bad: raise SystemExit(("Errors in the script:\n  " if lang == "en" else "Ошибки в скрипте:\n  ") + "\n  ".join(bad))
    tree = ast.parse(code); mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom): mods.add(n.module)
    names = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id[0].isupper() and not hasattr(builtins, n.id)]
    own = {t.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) for t in [n]} | {n.name for n in ast.walk(tree) if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
    saved = dict(sys.modules)
    for m in sorted(mods | {"clr"}):
        if m.split(".")[0] not in ("clr", "Autodesk", "System", "RevitServices"): continue
        parts = m.split(".")
        for i in range(1, len(parts) + 1):
            q = ".".join(parts[:i]); o = types.ModuleType(q); o.__path__ = []; o.__getattr__ = lambda k: Stub if not k.startswith("__") else (_ for _ in ()).throw(AttributeError(k))
            sys.modules.setdefault(q, o)
    db = sys.modules.get("Autodesk.Revit.DB")
    if db is not None:
        db.__all__ = sorted(set(names) - own - {"RK_OFFLINE", "RK_LANG"})
    env = {"RK_OFFLINE": True, "RK_LANG": lang, "__name__": "rk_bundle"}
    try: exec(compile(code, "<script>", "exec"), env)
    finally:
        for k in list(sys.modules):
            if k not in saved and k.split(".")[0] in ("clr", "Autodesk", "System", "RevitServices"): del sys.modules[k]
    return env


def svg(R, env, path):
    """isometric view: pipes coloured by system, parts as dots, open ends circled in red"""
    c, s = math.cos(math.radians(30)), 0.5; iso = lambda p: ((p[0] - p[1]) * c, -p[2] - (p[0] + p[1]) * s)
    sysn = sorted({t[0] for t in R.T}); col = ["#1f77b4", "#d2691e", "#2e8b57", "#8b008b", "#555555", "#b8860b"]
    pts = [iso(p) for t in R.T for p in t[3:5]] + [iso(q[2]) for q in R.noz]
    if not pts: return
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts); y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts); w = max(x1 - x0, y1 - y0, 1); m = w * .08; u = w / 1000
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.0f %.0f %.0f %.0f"><rect x="%.0f" y="%.0f" width="100%%" height="100%%" fill="white"/>' % (x0 - m, y0 - m, x1 - x0 + 2*m, y1 - y0 + 2*m, x0 - m, y0 - m)]
    for t in R.T:
        a, b = iso(t[3]), iso(t[4]); o.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s" stroke-width="%.1f" stroke-linecap="round"><title>%s d%g</title></line>' % (a + b + (col[sysn.index(t[0]) % 6], 6*u, html.escape(t[1]), t[2])))
    for k, p, M in R.I: a = iso(p); o.append('<circle cx="%.0f" cy="%.0f" r="%.1f" fill="#333"><title>%s</title></circle>' % (a + (5*u, html.escape(k))))
    for q in R.noz: a = iso(q[2]); o.append('<text x="%.0f" y="%.0f" font-size="%.1f" font-family="sans-serif">%s</text>' % (a[0] + 8*u, a[1] - 8*u, 16*u, html.escape("%s, %s" % (q[0], q[1]))))
    for w_, p, d in R.check()[0]: a = iso(p); o.append('<circle cx="%.0f" cy="%.0f" r="%.1f" fill="none" stroke="red" stroke-width="%.1f"/>' % (a + (14*u, 4*u)))
    with open(path, "w", encoding="utf-8") as f: f.write("\n".join(o) + "\n</svg>\n")


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("parts", nargs="+"); a.add_argument("--route", default="ROUTE"); a.add_argument("--svg"); a.add_argument("--lang", choices=("ru", "en"), default="ru"); o = a.parse_args(argv)
    env = load(o.parts, o.lang); tx = env["tx"]; R = env.get(o.route)
    if R is None: print(tx("Нет объекта %s", "No object named %s") % o.route, file=sys.stderr); return 2
    opened, bad = R.check(); L = {}
    for s, n, d, p, q in R.T: L[(s, d)] = L.get((s, d), 0) + env["dist"](p, q) / 1000
    print(tx("Деталей: %d, труб: %d, намеренно открытых концов: %d", "Parts: %d, pipes: %d, ends left open on purpose: %d") % (len(R.I), len(R.T), len(R.open_ok)))
    for (s, d), v in sorted(L.items()): print(tx("  %s, d%g: %.1f м", "  %s, d%g: %.1f m") % (s, d, v))
    for b in bad: print(tx("ЗАМЕЧАНИЕ: ", "ISSUE: ") + b)
    for w, p, d in opened: print(tx("ОТКРЫТЫЙ КОНЕЦ: %s %s d%g", "OPEN END: %s %s d%g") % (w, p, d))
    if o.svg: svg(R, env, o.svg); print(tx("Схема: ", "Drawing: ") + o.svg)
    if not (opened or bad): print(tx("Трасса сходится.", "The route closes."))
    return 1 if opened or bad else 0


if __name__ == "__main__": sys.exit(main())
