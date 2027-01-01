# rk_core: shared base for Revit scripts (Dynamo, pyRevit, RevitPythonShell).
# Lengths are millimetres, vectors are plain lists [x, y, z]; only xyz() converts to Revit feet.
# Syntax stays within Python 2.7, so the same file runs on IronPython 2.7, CPython3 and PythonNet3.

import clr, sys, math, uuid
clr.AddReference("RevitAPI")
clr.AddReference("RevitAPIUI")
clr.AddReference("System")
from System.Collections.Generic import List
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Plumbing import Pipe, PipeType, PipingSystemType, PipeSystemType, PipeSegment, PipeScheduleType
from Autodesk.Revit.DB.Structure import StructuralType
from Autodesk.Revit.UI import TaskDialog
from System.IO import Path as SPath, Directory as SDir, File as SFile, SearchOption
from System import Environment as SEnv

try: RK_OFFLINE
except NameError: RK_OFFLINE = False
IRON = sys.platform == "cli"        # IronPython; the other Dynamo engines are built on Python.NET

DYN = False
try:
    clr.AddReference("RevitServices")
    from RevitServices.Persistence import DocumentManager
    from RevitServices.Transactions import TransactionManager
    if DocumentManager.Instance.CurrentDBDocument is not None: DYN = True
except Exception: pass
if DYN:
    TransactionManager.Instance.ForceCloseTransaction()     # from here on the script opens its own transactions
    uiapp = DocumentManager.Instance.CurrentUIApplication
else: uiapp = __revit__
uidoc = uiapp.ActiveUIDocument
doc = uidoc.Document
app = uiapp.Application

FT = 304.8
PROJECT = u"Проект"                 # name shown in dialogs and in the undo list
PRE = u"Проект_"                    # prefix of everything the script creates
LOG = []
try: LANG = RK_LANG
except NameError: LANG = "ru"       # language of calculation messages: "ru" or "en"
def setup(project, lang=None):
    global PROJECT, PRE, LANG
    PROJECT = project; PRE = project + u"_"; LANG = lang or LANG
def tx(ru, en): return en if LANG == "en" else ru
def log(s): LOG.append(s)
def err(e): return u"%s" % (str(e).split("\n")[0],)
def trace_lines():
    """line numbers of the current exception, as numbered inside the Dynamo node"""
    tb = sys.exc_info()[2]; n = []
    while tb is not None: n.append(str(tb.tb_lineno)); tb = tb.tb_next
    return u", ".join(n)

def net_list(T, seq):
    """.NET List[T] from a Python sequence. Python.NET rejects List[T](python_list), so items are added one by one"""
    L = List[T]()
    for q in seq: L.Add(q)
    return L

# ---------- vectors and rotations ----------
X, Y, Z = [1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]
ID = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
def add(a, b, k=1.0): return [a[i] + b[i] * k for i in range(3)]
def neg(v): return [-a for a in v]
def dot(a, b): return sum(a[i] * b[i] for i in range(3))
def crs(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def dist(a, b): return math.sqrt(sum((a[i]-b[i])**2 for i in range(3)))
def unit(a):
    n = math.sqrt(dot(a, a)); return [x / n for x in a]
def frame(x, y):
    """rotation matrix whose columns are the part axes X, Y, Z in model coordinates; y is made perpendicular to x"""
    x = unit(x); y = unit(add(y, x, -dot(x, y))); return [x, y, crs(x, y)]
def app3(M, v):
    """M * v"""
    return [M[0][i]*v[0] + M[1][i]*v[1] + M[2][i]*v[2] for i in range(3)]
def tr(M):
    """transpose, which for a rotation is also the inverse"""
    return [[M[j][i] for j in range(3)] for i in range(3)]
def mul(A, B):
    """A * B: B is applied first"""
    return [app3(A, B[k]) for k in range(3)]
def rot_z(deg):
    w = math.radians(deg); c, s = round(math.cos(w), 12), round(math.sin(w), 12)
    return [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]
def axis_angle(R):
    """axis and angle (radians) of rotation R. At 180 degrees the antisymmetric part vanishes, so the axis is read from R + I"""
    c = max(-1.0, min(1.0, (R[0][0] + R[1][1] + R[2][2] - 1) / 2)); a = math.acos(c)
    if a < 1e-7: return [0, 0, 1.0], 0.0
    if math.pi - a < 1e-6:
        d = [math.sqrt(max(0, (R[i][i] + 1) / 2)) for i in range(3)]; k = d.index(max(d))
        return unit([(R[i][k] + (1.0 if i == k else 0.0)) for i in range(3)]), a
    return unit([R[1][2] - R[2][1], R[2][0] - R[0][2], R[0][1] - R[1][0]]), a
def split(M):
    """M = Rz * B: Rz is a turn about the vertical, B is the tilt baked into a rotated family variant"""
    q = M[0] if abs(M[0][2]) < 0.9 else M[1]; w = math.atan2(q[1], q[0]); c, s = math.cos(w), math.sin(w)
    Rz = [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]; B = mul(tr(Rz), M)
    return Rz, [[round(a, 9) + 0.0 for a in r] for r in B]
def xyz(v): return XYZ(v[0] / FT, v[1] / FT, v[2] / FT)          # point, mm -> ft
def vec(v): return XYZ(float(v[0]), float(v[1]), float(v[2]))    # direction, no conversion
def mm(p): return [p.X * FT, p.Y * FT, p.Z * FT]
def raw(p): return [p.X, p.Y, p.Z]

# ---------- model queries ----------
def ename(e):
    """element name; plain e.Name of a type is not readable in IronPython, and the engines need different fallbacks"""
    for get in (lambda: e.Name, lambda: Element.Name.GetValue(e), lambda: Element.Name.__get__(e)):
        try: return get()
        except Exception: pass
    return e.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_NAME).AsString()
def els(cls): return list(FilteredElementCollector(doc).OfClass(cls))
def named(cls, name):
    for e in els(cls):
        if ename(e) == name: return e
def loaded(): return dict((ename(f), f) for f in els(Family))
def pick_symbol(name, L):
    """first type of a family, activated: an inactive type cannot be placed. Call inside a transaction"""
    if name not in L: return None
    for i in L[name].GetFamilySymbolIds():
        s = doc.GetElement(i)
        if not s.IsActive: s.Activate()
        return s
def note(e):
    p = e.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS); return (p.AsString() or u"") if p is not None else u""
def set_note(e, s):
    try: e.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set(s)
    except Exception: pass
def level_at(z=0.0):
    """level closest to elevation z. ProjectElevation does not depend on the level type Elevation Base setting"""
    L = sorted(els(Level), key=lambda q: abs(q.ProjectElevation * FT - z)); return L[0] if L else None

def grid_base(g1, g2, ga, step=None, tol=60.0):
    """local origin at the intersection of grids g1 and ga, X towards g2. Returns (point, rotation matrix).
    step: expected g1-g2 distance, mm; a mismatch above tol stops the script before anything is changed"""
    key = lambda s: s.strip().upper().replace("A", u"А").replace("B", u"В")       # Latin A, B and Cyrillic А, В look the same
    gs = dict((key(ename(g)), g) for g in els(Grid))
    miss = [g for g in (g1, g2, ga) if key(g) not in gs]
    if miss: raise Exception(tx(u"в модели нет осей: ", u"grids not found in the model: ") + u", ".join(miss))
    def cross(a, b):
        c, d = gs[key(a)].Curve, gs[key(b)].Curve; p, r = raw(c.GetEndPoint(0)), raw(c.GetEndPoint(1)); q, s = raw(d.GetEndPoint(0)), raw(d.GetEndPoint(1))
        r = add(r, p, -1); s = add(s, q, -1); t = ((q[0]-p[0])*s[1] - (q[1]-p[1])*s[0]) / (r[0]*s[1] - r[1]*s[0])
        return [(p[0] + r[0]*t) * FT, (p[1] + r[1]*t) * FT, 0.0]
    a, b = cross(g1, ga), cross(g2, ga); log(tx(u"Привязка: оси %s и %s, шаг %s-%s = %.0f мм", u"Origin: grids %s and %s, spacing %s-%s = %.0f mm") % (g1, ga, g1, g2, dist(a, b)))
    if step and abs(dist(a, b) - step) > tol: raise Exception(tx(u"между осями %s и %s ожидалось %.0f мм", u"expected spacing between grids %s and %s is %.0f mm") % (g1, g2, step))
    ex = unit(add(b, a, -1)); return a, frame(ex, crs(Z, ex))

# ---------- model changes ----------
def step(name, fn):
    """one part of the job in its own transaction: a failure here does not undo the other parts"""
    t = Transaction(doc, PROJECT + u": " + name); t.Start()
    try:
        fn(); ok = t.Commit() == TransactionStatus.Committed
        log((u"%s: готово" if ok else u"%s: Revit отменил изменения") % name); return ok
    except Exception as x:
        n = trace_lines()
        if not t.HasEnded(): t.RollBack()
        log(u"ОШИБКА, %s: %s (строки %s)" % (name, err(x), n)); return False

def place(o, symbol, lv):
    """family instance at point o on a level. The overload is named explicitly: Python.NET may take the one
    with a host element instead, because a Level is an Element too"""
    try: new = doc.Create.NewFamilyInstance.Overloads[XYZ, FamilySymbol, Level, StructuralType]
    except Exception: new = doc.Create.NewFamilyInstance
    return new(xyz(o), symbol, lv, StructuralType.NonStructural)
def set_place(e, o, M):
    """move and rotate an instance to point o with axes M; True if it landed within 0.5 mm and 0.001 on every axis"""
    def now():
        t = e.GetTransform(); return mm(t.Origin), [raw(t.BasisX), raw(t.BasisY), raw(t.BasisZ)]
    doc.Regenerate(); p, C = now()
    if dist(p, o) > 0.01: ElementTransformUtils.MoveElement(doc, e.Id, xyz(add(o, p, -1)))
    v, a = axis_angle(mul(M, tr(C)))
    if a > 1e-6: ElementTransformUtils.RotateElement(doc, e.Id, Line.CreateBound(xyz(o), xyz(add(o, v, 1000.0))), a)
    doc.Regenerate(); p, C = now()
    if dist(p, o) > 0.01: ElementTransformUtils.MoveElement(doc, e.Id, xyz(add(o, p, -1))); doc.Regenerate(); p, C = now()
    return dist(p, o) < 0.5 and all(dist(C[i], M[i]) < 1e-3 for i in range(3))

def main(fn):
    """entry point: checks the document, catches errors, shows the log. Returns the log for OUT"""
    if RK_OFFLINE: return LOG
    try:
        log(u"Revit %s" % app.VersionNumber)
        if doc.IsFamilyDocument: log(u"Откройте проект (.rvt), а не семейство")
        else: fn()
    except Exception as x: log(u"ОШИБКА: %s (строки %s)" % (err(x), trace_lines()))
    if not DYN: print(u"\n".join(LOG))
    TaskDialog.Show(PROJECT, u"\n".join(LOG[-25:]))
    return LOG
