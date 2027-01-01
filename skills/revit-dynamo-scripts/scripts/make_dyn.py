#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Склеивает части скрипта и упаковывает их в один файл .dyn с единственным узлом Python.

  python make_dyn.py "Проект_1_Здание.dyn" rk_core.py rk_building.py my_building.py --revit 2026

Части идут в порядке аргументов: сначала библиотеки rk_*.py, последним - скрипт проекта.
Движок Python выбирается по версии Revit, синтаксис проверяется под этот движок.
"""
import argparse, ast, io, json, os, re, sys, uuid

ENGINES = ("IronPython2", "CPython3", "PythonNet3")


def default_engine(revit):
    """то, что работает без установки пакетов"""
    return "IronPython2" if revit <= 2022 else "CPython3" if revit <= 2026 else "PythonNet3"


def py3_only(tree):
    """конструкции, которых нет в Python 2.7"""
    bad = []
    for n in ast.walk(tree):
        what = None
        if isinstance(n, ast.JoinedStr): what = "f-строка"
        elif isinstance(n, ast.AnnAssign): what = "аннотация переменной"
        elif isinstance(n, ast.Nonlocal): what = "nonlocal"
        elif isinstance(n, ast.YieldFrom): what = "yield from"
        elif isinstance(n, (ast.AsyncFunctionDef, ast.Await)): what = "async/await"
        elif isinstance(n, ast.Starred) and isinstance(n.ctx, ast.Store): what = "распаковка со звёздочкой"
        elif type(n).__name__ == "NamedExpr": what = "оператор :="
        elif type(n).__name__ == "Match": what = "match"
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.MatMult): what = "оператор @"
        elif isinstance(n, ast.Raise) and n.cause is not None: what = "raise ... from"
        elif isinstance(n, ast.FunctionDef) and (n.returns or n.args.kwonlyargs or any(a.annotation for a in n.args.args)):
            what = "аннотации или аргументы только по имени"
        elif isinstance(n, ast.Call) and (sum(isinstance(a, ast.Starred) for a in n.args) > 1 or sum(k.arg is None for k in n.keywords) > 1):
            what = "несколько * или ** в вызове"
        elif isinstance(n, (ast.List, ast.Tuple, ast.Set)) and isinstance(getattr(n, "ctx", ast.Load()), ast.Load) and any(isinstance(e, ast.Starred) for e in n.elts):
            what = "звёздочка в списке"
        if what: bad.append("строка %d: %s" % (getattr(n, "lineno", 0), what))
    return bad


def bundle(paths):
    """один текст из нескольких файлов; строки с объявлением кодировки убираются: в узле Dynamo они дают ошибку"""
    out = []
    for p in paths:
        with io.open(p, encoding="utf-8-sig") as f: s = f.read().replace("\r\n", "\n")
        s = re.sub(r"^#.*coding[:=].*\n", "", s, count=1)
        out.append("# ===== %s =====\n%s" % (os.path.basename(p), s.rstrip("\n")))
    return "\n\n".join(out) + "\n"


def check(code, engine):
    # CPython3 в Dynamo - это Python 3.8 или 3.9: более новый синтаксис там не запустится
    try: tree = ast.parse(code, feature_version=(3, 8)) if engine == "CPython3" else ast.parse(code)
    except SyntaxError as e: return ["синтаксис, строка %s: %s" % (e.lineno, e.msg)]
    bad = py3_only(tree) if engine == "IronPython2" else []
    if not any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "OUT" for t in n.targets) for n in ast.walk(tree)):
        bad.append("нет строки OUT = ...: узел ничего не вернёт")
    return bad


def dyn(name, code, engine, revit):
    node, port = uuid.uuid4().hex, uuid.uuid4().hex
    return {
        "Uuid": str(uuid.uuid4()), "IsCustomNode": False, "Description": "", "Name": name,
        "ElementResolver": {"ResolutionMap": {}}, "Inputs": [], "Outputs": [],
        "Nodes": [{
            "ConcreteType": "PythonNodeModels.PythonNode, PythonNodeModels", "NodeType": "PythonScriptNode",
            "Code": code.replace("\n", "\r\n"), "Engine": engine, "VariableInputPorts": True, "Id": node, "Inputs": [],
            "Outputs": [{"Id": port, "Name": "OUT", "Description": "Result of the python script",
                         "UsingDefaultValue": False, "Level": 2, "UseLevels": False, "KeepListStructure": False}],
            "Replication": "Disabled", "Description": "Runs an embedded Python script."}],
        "Connectors": [], "Dependencies": [], "NodeLibraryDependencies": [], "Author": "", "Bindings": [],
        "View": {
            # Ручной запуск: иначе скрипт сработает сразу при открытии файла.
            "Dynamo": {"ScaleFactor": 1.0, "HasRunWithoutCrash": True, "IsVisibleInDynamoLibrary": True,
                       "Version": "2.5.0.7460" if revit <= 2022 else "2.13.0.0", "RunType": "Manual", "RunPeriod": "1000"},
            "Camera": {"Name": "Background Preview", "EyeX": -17.0, "EyeY": 24.0, "EyeZ": 50.0, "LookX": 12.0,
                       "LookY": -13.0, "LookZ": -58.0, "UpX": 0.0, "UpY": 1.0, "UpZ": 0.0},
            "NodeViews": [{"ShowGeometry": True, "Name": name, "Id": node, "IsSetAsInput": False,
                           "IsSetAsOutput": False, "Excluded": False, "X": 300.0, "Y": 200.0}],
            "Annotations": [], "X": 0.0, "Y": 0.0, "Zoom": 1.0}}


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out"); a.add_argument("parts", nargs="+")
    a.add_argument("--revit", type=int, required=True, help="год версии Revit")
    a.add_argument("--engine", choices=ENGINES, help="по умолчанию - встроенный в эту версию Revit")
    o = a.parse_args(argv); o.engine = o.engine or default_engine(o.revit)
    if o.engine == "CPython3" and o.revit < 2022: a.error("в Revit %d есть только IronPython2" % o.revit)
    code = bundle(o.parts); bad = check(code, o.engine)
    if bad:
        print("Не упаковано:\n  " + "\n  ".join(bad), file=sys.stderr); return 1
    with io.open(o.out, "w", encoding="utf-8") as f:
        json.dump(dyn(os.path.splitext(os.path.basename(o.out))[0], code, o.engine, o.revit), f, ensure_ascii=False, indent=2)
    print("%s: %d строк, %s" % (o.out, code.count("\n"), o.engine))
    if o.engine == "IronPython2" and o.revit >= 2023:
        print("Внимание: в Revit %d нет IronPython2, нужен пакет DynamoIronPython2.7." % o.revit)
    if o.engine == "PythonNet3" and o.revit <= 2026:
        print("Внимание: в Revit %d нужен пакет PythonNet3 Engine (доступен для Revit 2025 и 2026)." % o.revit)
    return 0


if __name__ == "__main__": sys.exit(main())
