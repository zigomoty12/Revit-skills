#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Создаёт заготовку плагина Revit: расчёт без Revit (Core), команды и лента (Revit), тесты.

  python new_addin.py PipeTools --vendor MYCO --out D:\\Projects
"""
import argparse, io, os, re, sys, uuid

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "template")


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("name", help="имя латиницей, например PipeTools"); a.add_argument("--vendor", default="MYCO", help="4 и более латинских букв или цифр"); a.add_argument("--out", default=".")
    o = a.parse_args(argv)
    if not re.match(r"^[A-Z][A-Za-z0-9]+$", o.name): a.error("имя - латиница и цифры, первая буква заглавная")
    if not re.match(r"^[A-Za-z0-9]{4,}$", o.vendor): a.error("vendor - не короче 4 латинских букв или цифр")
    root = os.path.join(o.out, o.name)
    if os.path.exists(root): a.error("папка уже есть: " + root)
    # у каждого плагина свой AddInId: при совпадении Revit загрузит только один из двух
    sub = {"__NAME__": o.name, "__GUID__": str(uuid.uuid4()).upper(), "__VENDOR__": o.vendor}
    def fix(s):
        for k, v in sub.items(): s = s.replace(k, v)
        return s
    for d, _, files in os.walk(TEMPLATE):
        for f in files:
            rel = os.path.relpath(os.path.join(d, f), TEMPLATE)
            dst = os.path.join(root, ".gitignore" if rel == "gitignore.txt" else fix(rel)); os.makedirs(os.path.dirname(dst), exist_ok=True)
            with io.open(os.path.join(d, f), encoding="utf-8") as r, io.open(dst, "w", encoding="utf-8") as w: w.write(fix(r.read()))
    print("Создано: " + root); return 0


if __name__ == "__main__": sys.exit(main())
