#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка репозитория перед отправкой: python tools/check.py   (--fix - обновить общие файлы)"""
import filecmp, glob, io, json, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); bad = []
DYN, PIPE = "skills/revit-dynamo-scripts", "skills/revit-pipe-modeling"

# Скиллы ставятся по одному, поэтому общие файлы лежат в обоих. Исходник - в revit-dynamo-scripts.
for f in ("rk_core.py", "make_dyn.py"):
    a, b = "%s/scripts/%s" % (DYN, f), "%s/scripts/%s" % (PIPE, f)
    if "--fix" in sys.argv: shutil.copyfile(a, b)
    if not filecmp.cmp(a, b, shallow=False): bad.append("%s отличается от %s: запустите с --fix" % (b, a))

for d in sorted(glob.glob("skills/*/")):
    name = os.path.basename(d.rstrip("/\\")); s = io.open(d + "SKILL.md", encoding="utf-8").read(); m = re.match(r"---\nname: (\S+)\ndescription: (.+)\n---\n", s)
    if not m: bad.append(name + ": шапка SKILL.md должна состоять из name и description"); continue
    if m.group(1) != name: bad.append(name + ": name не совпадает с папкой")
    if len(m.group(2)) > 1024 or re.search(r"[<>]|: ", m.group(2)): bad.append(name + ": description длиннее 1024 знаков либо содержит < > или двоеточие с пробелом")
    for p in set(re.findall(r"`((?:scripts|assets|references)/[\w./-]+\w)`", s)):
        if not os.path.exists(d + p): bad.append("%s: нет файла %s" % (name, p))
for f in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"): json.load(io.open(f, encoding="utf-8"))

# В публичный репозиторий не должны попасть модели, чертежи и ключи.
for d, _, files in os.walk("."):
    if ".git" in d.split(os.sep): continue
    for f in files:
        if re.search(r"\.(rvt|rfa|rte|dwg|rcs|rcp|dll|exe|pfx|snk|lic|key)$", f, re.I): bad.append("лишний файл: " + os.path.join(d, f))
for b in bad: print("ОШИБКА: " + b)
code = subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests"])
sys.exit(1 if bad or code else 0)
