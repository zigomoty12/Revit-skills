# rk_family: семейства Revit из кода - геометрия, соединители труб, параметры размеров. Нужен rk_core.

TEMPLATE = u""       # шаблон "Метрическая система, типовая модель.rft"; пусто - найти самому
OUT_DIR = u""        # папка для .rfa; пусто - "Семейства <проект>" рядом с файлом модели
REBUILD = False      # True - построить заново и те семейства, что уже есть в проекте

# ключ: (имя, R, G, B)
MATS = {"steel": (u"Сталь", 190, 194, 198), "flange": (u"Фланец", 150, 152, 155), "bolt": (u"Крепёж", 110, 110, 112), "plastic": (u"Пластик серый", 95, 100, 105),
        "frame": (u"Рама", 60, 90, 130), "cabinet": (u"Шкаф", 205, 208, 210), "tank": (u"Ёмкость", 225, 228, 220), "blue": (u"Арматура синяя", 25, 90, 170),
        "black": (u"Чёрный", 45, 45, 48), "red": (u"Ручка красная", 200, 30, 30), "in": (u"Патрубок вход", 40, 160, 70), "out": (u"Патрубок выход", 30, 120, 220)}

class Builder(object):
    """геометрия семейства; B - поворот, вшиваемый в семейство (обычно единичный)"""
    def __init__(self, fdoc, B=ID):
        self.d = fdoc; self.B = B; self.f = fdoc.FamilyCreate; self.forms = []; self.con = []; self.mats = {}
    def P(self, v): return xyz(app3(self.B, v))
    def D(self, v): return vec(app3(self.B, v))
    def mat(self, k):
        if k not in self.mats:
            n, r, g, b = MATS[k]; i = Material.Create(self.d, n); self.d.GetElement(i).Color = Color(r, g, b); self.mats[k] = i
        return self.mats[k]
    def keep(self, e, m):
        try: e.get_Parameter(BuiltInParameter.MATERIAL_ID_PARAM).Set(self.mat(m))
        except Exception as x: log(u"  материал не назначен: " + err(x))
        self.forms.append(e); return e
    def plane(self, o, n): return SketchPlane.Create(self.d, Plane.CreateByNormalAndOrigin(self.D(n), self.P(o)))
    def side(self, n):
        """две оси, перпендикулярные n"""
        u = unit(crs(n, Z if abs(n[2]) < 0.9 else X)); return u, crs(n, u)
    def circle(self, c, u, v, r):
        """окружность из двух дуг: замкнутая дуга в контур не принимается"""
        a = CurveArray(); p = [add(c, u, r), add(c, v, r), add(c, u, -r), add(c, v, -r)]
        a.Append(Arc.Create(self.P(p[0]), self.P(p[2]), self.P(p[1]))); a.Append(Arc.Create(self.P(p[2]), self.P(p[0]), self.P(p[3]))); return a
    def cyl(self, o, n, L, d, m):
        """цилиндр диаметром d от точки o на длину L по направлению n"""
        n = unit(n); u, v = self.side(n); A = CurveArrArray(); A.Append(self.circle(o, u, v, d / 2.0))
        return self.keep(self.f.NewExtrusion(True, A, self.plane(o, n), L / FT), m)
    def sleeve(self, o, n, L, d, D, m):
        """втулка: наружный D, отверстие d"""
        n = unit(n); u, v = self.side(n); A = CurveArrArray(); A.Append(self.circle(o, u, v, D / 2.0)); A.Append(self.circle(o, u, v, d / 2.0))
        return self.keep(self.f.NewExtrusion(True, A, self.plane(o, n), L / FT), m)
    def studs(self, o, n, L, d, K, k, m="bolt"):
        """k стержней диаметром d по окружности K; половинный сдвиг - болты не попадают на оси"""
        n = unit(n); u, v = self.side(n); A = CurveArrArray()
        for i in range(k):
            w = 2 * math.pi * (i + 0.5) / k; A.Append(self.circle(add(add(o, u, K/2.0*math.cos(w)), v, K/2.0*math.sin(w)), u, v, d / 2.0))
        return self.keep(self.f.NewExtrusion(True, A, self.plane(o, n), L / FT), m)
    def disc(self, o, n, D, K, k, hole, t, m="flange"):
        """диск фланца: наружный D, k отверстий hole по окружности K, толщина t"""
        n = unit(n); u, v = self.side(n); A = CurveArrArray(); A.Append(self.circle(o, u, v, D / 2.0))
        for i in range(k):
            w = 2 * math.pi * (i + 0.5) / k; A.Append(self.circle(add(add(o, u, K/2.0*math.cos(w)), v, K/2.0*math.sin(w)), u, v, hole / 2.0))
        return self.keep(self.f.NewExtrusion(True, A, self.plane(o, n), t / FT), m)
    def box(self, c, sx, sy, sz, m):
        """параллелепипед: c - центр нижней грани"""
        q = [[c[0] + a*sx/2.0, c[1] + b*sy/2.0, c[2]] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; a = CurveArray()
        for i in range(4): a.Append(Line.CreateBound(self.P(q[i]), self.P(q[(i+1) % 4])))
        A = CurveArrArray(); A.Append(a); return self.keep(self.f.NewExtrusion(True, A, self.plane(c, Z), sz / FT), m)
    def rev(self, o, n, prof, m):
        """тело вращения вокруг оси (o, n); prof - точки (вдоль оси, радиус), третья величина - точка дуги до следующей"""
        n = unit(n); u, v = self.side(n); pt = lambda q: self.P(add(add(o, n, q[0]), u, q[1])); a = CurveArray(); k = len(prof)
        for i in range(k):
            p, q = prof[i], prof[(i+1) % k]
            a.Append(Arc.Create(pt(p), pt(q), pt(p[2])) if len(p) > 2 else Line.CreateBound(pt(p), pt(q)))
        A = CurveArrArray(); A.Append(a); ax = Line.CreateBound(self.P(o), self.P(add(o, n, 100.0)))
        return self.keep(self.f.NewRevolution(True, A, self.plane(o, crs(n, u)), ax, 0.0, 2 * math.pi), m)
    def bend(self, start, tan, c, r, m):
        """гиб 90 градусов: сечение радиуса r в точке start, касательная tan, центр гиба c"""
        tan = unit(tan); e = unit(add(start, c, -1)); z = unit(crs(e, tan)); v = crs(tan, e); R = dist(start, c); end = add(c, tan, R); back = neg(e)
        # Revit сам выбирает направление вращения: перебираются оба торца и знаки угла, годный вариант узнаётся по торцам
        q = math.pi / 2; why = u""; good = lambda g: self.face([g], start, neg(tan)) is not None and self.face([g], end, back) is not None
        for o, u1, u2, n0 in ((start, e, v, tan), (end, tan, v, back)):
            for a0, a1 in ((0.0, q), (-q, 0.0), (3 * q, 4 * q)):
                g = None
                try:
                    A = CurveArrArray(); A.Append(self.circle(o, u1, u2, r))
                    g = self.f.NewRevolution(True, A, self.plane(o, n0), Line.CreateBound(self.P(c), self.P(add(c, z, 100.0))), a0, a1)
                    self.d.Regenerate()
                    if good(g): return self.keep(g, m)
                except Exception as x: why = err(x)
                if g is not None: self.d.Delete(g.Id)
        raise Exception(u"гиб не построен: " + why)
    def face(self, forms, pos, n):
        """плоская грань с наружной нормалью n, содержащая точку pos; из нескольких - наименьшая"""
        opt = Options(); opt.ComputeReferences = True; best = None; N = app3(self.B, unit(n)); Q = self.P(pos)
        for e in forms:
            geo = e.get_Geometry(opt)
            if geo is None: continue
            for s in geo:
                if not isinstance(s, Solid): continue
                for f in s.Faces:
                    if not isinstance(f, PlanarFace) or dot(raw(f.FaceNormal), N) < 0.9999: continue
                    if abs(dot(add(mm(Q), mm(f.Origin), -1), N)) > 0.2 or f.Project(Q) is None: continue
                    if best is None or f.Area < best.Area: best = f
        return best
    def conn(self, pos, n, dn, name=None, flow=None):
        """соединитель трубы диаметром dn на грани в точке pos с нормалью n; name - у оборудования; flow: 1 - вход, 2 - выход"""
        self.d.Regenerate(); f = self.face(self.forms, pos, n)
        if f is None: raise Exception(u"нет грани для соединителя d%d" % dn)
        c = ConnectorElement.CreatePipeConnector(self.d, PipeSystemType.Global if name else PipeSystemType.Fitting, f.Reference)
        try: c.Radius = dn / 2.0 / FT
        except Exception:
            p = c.get_Parameter(BuiltInParameter.CONNECTOR_RADIUS)
            if p is not None and not p.IsReadOnly: p.Set(dn / 2.0 / FT)
            else: c.get_Parameter(BuiltInParameter.CONNECTOR_DIAMETER).Set(dn / FT)
        for bip, v in ((BuiltInParameter.RBS_PIPE_FLOW_DIRECTION_PARAM, flow), (BuiltInParameter.RBS_CONNECTOR_DESCRIPTION, name)):
            if v is not None:
                try: c.get_Parameter(bip).Set(v)
                except Exception: pass
        self.d.Regenerate(); d = dist(mm(c.Origin), mm(self.P(pos)))
        if d > 0.5: log(u"  соединитель d%d смещён на %.1f мм: он всегда встаёт в центр грани" % (dn, d))
        self.con.append(c); return c
    def link(self, a, b):
        """связать соединители: расход проходит сквозь деталь"""
        try: self.con[a].SetLinkedConnectorElement(self.con[b])
        except Exception: pass

class Recorder(object):
    """выполняет то же построение без Revit и запоминает соединители: по ним считается трасса"""
    def __init__(self): self.ports = []
    def conn(self, pos, n, dn, name=None, flow=None): self.ports.append(([float(a) for a in pos], unit(n), float(dn), name))
    def __getattr__(self, k): return lambda *a, **q: None

# ================= СПИСОК СЕМЕЙСТВ =================
FAM = {}; ORDER = []; BOX = {}
def fam(key, name, cat, part, fn, desc=u""):
    """cat: F - деталь труб, A - арматура, E - оборудование; part - имя PartType: Elbow, Tee, Transition, Union, Cap, ValveBreaksInto"""
    FAM[key] = (PRE + name, cat, part, fn, desc); ORDER.append(key)
def fam_box(key, name, W, D, H, nozzles=(), mat="cabinet", desc=u""):
    """оборудование-короб с размерами-параметрами. Ноль - задний левый нижний угол, перёд смотрит в -Y.
    nozzles: (имя, сторона f/b/t, x, z (для t - отступ от задней грани), d, 1 вход / 2 выход)"""
    FAM[key] = (PRE + name, "E", None, None, desc); ORDER.append(key); BOX[key] = (float(W), float(D), float(H), nozzles, mat)
STUB = 100.0                        # вылет патрубков короба
def box_port(key, q):
    W, D, H, N, m = BOX[key]; t, s, x, z, dn, io = q; x = float(x); z = float(z)
    if s == "f": return [x, -D - STUB, z], neg(Y)
    if s == "b": return [x, STUB, z], Y
    return [x, -z, H + STUB], Z
def ports(key):
    """соединители изделия: [(точка, нормаль, d, имя)] в его осях"""
    r = Recorder()
    if key in BOX:
        for q in BOX[key][3]: p, n = box_port(key, q); r.conn(p, n, q[4], q[0])
    else: FAM[key][3](r)
    return r.ports

# ================= КОРОБ С ПАРАМЕТРАМИ =================
def addp(fm, name, inst):
    """параметр длины; три способа - для разных версий API"""
    for p in fm.Parameters:
        if p.Definition.Name == name: return p
    why = None
    for make_p in (lambda: fm.AddParameter(name, GroupTypeId.Geometry, SpecTypeId.Length, inst), lambda: fm.AddParameter(name, BuiltInParameterGroup.PG_GEOMETRY, SpecTypeId.Length, inst),
                   lambda: fm.AddParameter(name, BuiltInParameterGroup.PG_GEOMETRY, ParameterType.Length, inst)):
        try: return make_p()
        except Exception as x: why = x
    raise Exception(u"параметр «%s» не создан: %s" % (name, err(why)))

class ParamBox(object):
    def __init__(self, b, fm, key, free):
        """free: True - меняются длина, ширина, высота; False - только высота"""
        self.b = b; self.fm = fm; self.key = key; self.W, self.D, self.H, self.noz, self.m = BOX[key]; self.free = free; self.p = {}; self.v = {}
        self.par(u"Высота", self.H, True); self.par(u"Вылет_патрубка", STUB, False); self.par(u"z_верх", self.H + STUB, True, u"Высота + Вылет_патрубка")
        if free: self.par(u"Длина", self.W, True); self.par(u"Ширина", self.D, True); self.par(u"z_перед", self.D + STUB, True, u"Ширина + Вылет_патрубка")
        else: self.v[u"Ширина"] = self.D; self.v[u"z_перед"] = self.D + STUB
    def par(self, n, v, inst, f=None):
        p = addp(self.fm, n, inst); self.fm.Set(p, v / FT); self.p[n] = p; self.v[n] = v
        if f: self.fm.SetFormula(p, f)
    def ext(self, loop, n, up, lo, m):
        """призма от плоскости через ноль; up и lo - имена параметров или число"""
        val = lambda q: q if isinstance(q, float) else self.v[q]; A = CurveArrArray(); A.Append(loop)
        e = self.b.f.NewExtrusion(True, A, self.b.plane([0, 0, 0], n), val(up) / FT)
        if val(lo): e.StartOffset = val(lo) / FT
        for q, bip in ((up, BuiltInParameter.EXTRUSION_END_PARAM), (lo, BuiltInParameter.EXTRUSION_START_PARAM)):
            if not isinstance(q, float) and q in self.p: self.fm.AssociateElementParameterToFamilyParameter(e.get_Parameter(bip), self.p[q])
        return self.b.keep(e, m)
    def build(self):
        W, D = self.W, self.D; q = [[0, -D, 0], [W, -D, 0], [W, 0, 0], [0, 0, 0]]; a = CurveArray()
        for i in range(4): a.Append(Line.CreateBound(self.b.P(q[i]), self.b.P(q[(i+1) % 4])))
        self.body = self.ext(a, Z, u"Высота", 0.0, self.m)
        for t, s, x, z, dn, io in self.noz:
            c = "in" if io == 1 else "out"; r = dn / 2.0 + 3
            if s == "f": self.ext(self.b.circle([x, 0, z], X, Z, r), neg(Y), u"z_перед", u"Ширина", c)
            elif s == "b": self.ext(self.b.circle([x, 0, z], X, Z, r), Y, u"Вылет_патрубка", 0.0, c)
            else: self.ext(self.b.circle([x, -float(z), 0], X, Y, r), Z, u"z_верх", u"Высота", c)
        if self.free: self.bind()
        self.b.d.Regenerate(); self.flex()
        for q in self.noz: p, n = box_port(self.key, q); self.b.conn(p, n, q[4], q[0], q[5])
    def bind(self):
        """опорные плоскости с размерами-параметрами и привязка к ним граней"""
        d = self.b.d; f = self.b.f; W, D = self.W, self.D; d.Regenerate()
        vs = [v for v in FilteredElementCollector(d).OfClass(ViewPlan) if not v.IsTemplate]; vs = [v for v in vs if v.ViewType == ViewType.FloorPlan] or vs
        if not vs: raise Exception(u"в шаблоне нет плана")
        vw = vs[0]; zero = {}
        for rp in FilteredElementCollector(d).OfClass(ReferencePlane):
            for k, a in ((0, X), (1, Y)):
                if abs(dot(raw(rp.Normal), a)) > 0.999 and abs(mm(rp.BubbleEnd)[k]) < 0.5 and k not in zero: zero[k] = rp
        if len(zero) < 2: raise Exception(u"в шаблоне нет осевых плоскостей")
        def rplane(k, c, name):
            a, q = ([c, -3000.0, 0.0], [c, 3000.0, 0.0]) if k == 0 else ([-3000.0, c, 0.0], [3000.0, c, 0.0])
            rp = f.NewReferencePlane(self.b.P(a), self.b.P(q), vec(Z), vw)
            try: rp.Name = name
            except Exception: pass
            return rp
        def dim(k, rp, c, par, off):
            a, q = ([0.0, off, 0.0], [c, off, 0.0]) if k == 0 else ([off, 0.0, 0.0], [off, c, 0.0]); R = ReferenceArray()
            R.Append(zero[k].GetReference()); R.Append(rp.GetReference())
            f.NewLinearDimension(vw, Line.CreateBound(self.b.P(a), self.b.P(q)), R).FamilyLabel = self.p[par]
        PL = {(0, 0.0): zero[0], (1, 0.0): zero[1], (0, W): rplane(0, W, u"Правый бок"), (1, -D): rplane(1, -D, u"Фасад")}
        d.Regenerate(); dim(0, PL[(0, W)], W, u"Длина", 700.0); dim(1, PL[(1, -D)], -D, u"Ширина", -700.0); d.Regenerate(); op = Options(); op.ComputeReferences = True
        for k, val in ((0, 0.0), (0, W), (1, 0.0), (1, -D)):
            hit = None
            for g in self.body.get_Geometry(op):
                if not isinstance(g, Solid): continue
                for q in g.Faces:
                    if isinstance(q, PlanarFace) and abs(dot(raw(q.FaceNormal), X if k == 0 else Y)) > 0.999 and abs(mm(q.Origin)[k] - val) < 0.5: hit = q
            if hit is None: raise Exception(u"не найдена грань %s=%.0f" % ("xy"[k], val))
            f.NewAlignment(vw, PL[(k, val)].GetReference(), hit.Reference)
    def flex(self):
        """меняет параметры и сверяет габарит: параметр может существовать и ничего не двигать"""
        f = 1.0 if self.free else 0.0
        for a, q, h in ((200.0, 100.0, 150.0), (-50.0, -50.0, -50.0), (0.0, 0.0, 0.0)):
            W, D, H = self.W + a * f, self.D + q * f, self.H + h; self.fm.Set(self.p[u"Высота"], H / FT)
            if self.free: self.fm.Set(self.p[u"Длина"], W / FT); self.fm.Set(self.p[u"Ширина"], D / FT)
            self.b.d.Regenerate(); b = self.body.get_BoundingBox(None); got = [b.Min.X * FT, b.Max.X * FT, b.Min.Y * FT, b.Max.Y * FT, b.Max.Z * FT]
            if max([abs(u - w) for u, w in zip(got, (0.0, W, -D, 0.0, H))]) > 0.5: raise Exception(u"размеры не тянут геометрию: " + u", ".join([u"%.0f" % u for u in got]))

# ================= СОЗДАНИЕ И ЗАГРУЗКА =================
def find_template():
    if TEMPLATE and SFile.Exists(TEMPLATE): return TEMPLATE
    ver = int("".join([q for q in app.VersionNumber if q.isdigit()]) or 2021); roots = []
    try: roots.append(app.FamilyTemplatePath)
    except Exception: pass
    base = SPath.Combine(SEnv.GetFolderPath(SEnv.SpecialFolder.CommonApplicationData), "Autodesk")
    for y in range(ver, 2015, -1):          # шаблон более новой версии Revit не откроется
        r = SPath.Combine(base, "RVT %d" % y, "Family Templates"); roots += [SPath.Combine(r, "Russian"), r]
    for r in roots:
        if not r or not SDir.Exists(r): continue
        try: fs = list(SDir.GetFiles(r, "*.rft", SearchOption.AllDirectories))
        except Exception: continue
        for pat in (u"метрическая система, типовая модель.rft", u"metric generic model.rft"):
            for f in fs:
                if SPath.GetFileName(f).lower() == pat: return f
    clr.AddReference("System.Windows.Forms")
    from System.Windows.Forms import OpenFileDialog, DialogResult
    w = OpenFileDialog(); w.Title = u"Укажите шаблон: Метрическая система, типовая модель.rft"; w.Filter = u"Шаблон семейства (*.rft)|*.rft"
    return w.FileName if w.ShowDialog() == DialogResult.OK else None

def out_dir():
    r = OUT_DIR
    if not r:
        p = doc.PathName; d = SPath.GetDirectoryName(p) if p else u""
        if not d or not SDir.Exists(d): d = SEnv.GetFolderPath(SEnv.SpecialFolder.MyDocuments)
        r = SPath.Combine(d, u"Семейства " + PROJECT)
    if not SDir.Exists(r): SDir.CreateDirectory(r)
    return r

LoadOpt = None
if IRON:
    class LoadOpt(IFamilyLoadOptions):
        def OnFamilyFound(self, used, over): over.Value = True; return True
        def OnSharedFamilyFound(self, fam, used, src, over): over.Value = True; return True
elif not RK_OFFLINE:
    # PythonNet3: нужно своё пространство имён, новое при каждом запуске; out-параметр возвращается вторым.
    # В CPython3 (Python.NET 2.5) интерфейсы .NET не поддержаны: класс не создастся или загрузка не пройдёт.
    try:
        class LoadOpt(IFamilyLoadOptions):
            __namespace__ = "rk_" + uuid.uuid4().hex
            def OnFamilyFound(self, used, over): return True, True
            def OnSharedFamilyFound(self, fam, used, src, over): return True, True
    except Exception: LoadOpt = None

def load_family(fd, name):
    if name not in loaded(): fd.LoadFamily(doc); return
    try:
        if LoadOpt is None: raise Exception(u"движок Python не умеет заменять семейства")
        fd.LoadFamily(doc, LoadOpt())
    except Exception as x: log(u"  %s: файл .rfa обновлён, а в проекте осталось прежнее семейство (%s). Загрузите файл вручную" % (name, err(x)))

def make(key, tpl, folder, free=True, B=ID, suffix=u""):
    """создать одно семейство, сохранить .rfa, загрузить в проект"""
    name, c, part, fn, desc = FAM[key]; name += suffix; fd = app.NewFamilyDocument(tpl); t = Transaction(fd, PROJECT)
    try:
        t.Start(); fa = fd.OwnerFamily
        fa.FamilyCategory = fd.Settings.Categories.get_Item({"F": BuiltInCategory.OST_PipeFitting, "A": BuiltInCategory.OST_PipeAccessory, "E": BuiltInCategory.OST_MechanicalEquipment}[c])
        # детали труб стоят под любым углом, поэтому "всегда вертикально" снимается
        for bip, v in ((BuiltInParameter.FAMILY_ALWAYS_VERTICAL, 1 if c == "E" else 0), (BuiltInParameter.FAMILY_WORK_PLANE_BASED, 0)):
            p = fa.get_Parameter(bip)
            if p is not None and not p.IsReadOnly: p.Set(v)
        if part:
            try: fa.get_Parameter(BuiltInParameter.FAMILY_CONTENT_PART_TYPE).Set(int(getattr(PartType, part)))
            except Exception as x: log(u"  %s: тип детали не задан (%s)" % (name, err(x)))
        fm = fd.FamilyManager
        if fm.CurrentType is None or not ename(fm.CurrentType).strip(): fm.NewType(name[len(PRE):])
        b = Builder(fd, B)
        if key in BOX: ParamBox(b, fm, key, free).build()
        else: fn(b)
        if desc:
            try: fm.Set(fm.get_Parameter(BuiltInParameter.ALL_MODEL_DESCRIPTION), desc)
            except Exception as x: log(u"  %s: описание не записано (%s)" % (name, err(x)))
        if t.Commit() != TransactionStatus.Committed: raise Exception(u"Revit отменил создание")
        o = SaveAsOptions(); o.OverwriteExistingFile = True; fd.SaveAs(SPath.Combine(folder, name + u".rfa"), o); load_family(fd, name)
        if key in BOX: log(u"%s: меняются %s" % (name, u"длина, ширина, высота" if free else u"только высота"))
        return True
    except Exception as x:
        n = trace_lines()
        if t.HasStarted() and not t.HasEnded(): t.RollBack()
        log(u"%s %s: %s (строки %s)" % (u"Не вышло с меняемой длиной," if key in BOX and free else u"ОШИБКА", name, err(x), n)); return False
    finally: fd.Close(False)

def make_all():
    """создать все семейства списка, которых ещё нет в проекте; True - готовы все"""
    tpl = find_template()
    if not tpl: log(u"Шаблон семейства не выбран, ничего не создано"); return False
    folder = out_dir(); log(u"Папка: " + folder); L = loaded(); need = [k for k in ORDER if REBUILD or FAM[k][0] not in L]
    # короб не дался с меняемой длиной - повтор, где меняется только высота
    ok = sum([1 for k in need if make(k, tpl, folder) or (k in BOX and make(k, tpl, folder, False))])
    log(u"Создано семейств: %d из %d, уже были: %d" % (ok, len(need), len(ORDER) - len(need))); return ok == len(need)
