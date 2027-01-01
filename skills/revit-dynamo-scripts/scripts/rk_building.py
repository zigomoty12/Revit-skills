# rk_building: простое здание по чертежам АР - уровень, оси, стены, плиты. Нужен rk_core.

def seg(a, b): return Line.CreateBound(xyz(a), xyz(b))
def ring(p): return [seg(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
def mine(cls):
    """экземпляры, чей тип создан этим скриптом: по ним видно, что часть здания уже построена"""
    return [q for q in els(cls) if ename(doc.GetElement(q.GetTypeId())).startswith(PRE)]

def layer_type(cls, name, th, rgb=(160, 160, 160)):
    """тип стены, пола или кровли (WallType, FloorType, RoofType) из одного слоя толщиной th"""
    old = named(cls, PRE + name)
    if old is not None: return old
    m = named(Material, PRE + name)
    if m is None: m = doc.GetElement(Material.Create(doc, PRE + name)); m.Color = Color(*rgb)
    why = u"нет подходящего типа"
    for q in els(cls):
        if cls is WallType and q.Kind != WallKind.Basic: continue
        try:
            if q.GetCompoundStructure() is None: continue
            t = q.Duplicate(PRE + name)
        except Exception as x: why = err(x); continue
        # полу и кровле обязателен NoEndCap; стене он нужен, только если слой без него не принят
        for cap in ((False, True) if cls is WallType else (True, False)):
            try:
                c = CompoundStructure.CreateSingleLayerCompoundStructure(MaterialFunctionAssignment.Structure, th / FT, m.Id)
                if cap: c.EndCap = EndCapCondition.NoEndCap
                t.SetCompoundStructure(c); return t
            except Exception as x: why = err(x)
        doc.Delete(t.Id)
    raise Exception(u"тип «%s» не создан: %s" % (name, why))

def check_grids(GX, GY):
    """False, если одноимённая ось уже стоит в другом месте: скрипт запущен не в том проекте"""
    for g in els(Grid):
        p = mm(g.Curve.GetEndPoint(0))
        for n, v, k in [(n, v, 0) for n, v in GX] + [(n, v, 1) for n, v in GY]:
            if ename(g) == n and abs(p[k] - v) > 1: log(u"Ось «%s» уже есть и стоит в другом месте, ничего не изменено." % n); return False
    return True
def build_grids(GX, GY, out=2500.0):
    """GX, GY: ((имя, координата), ...); оси продлеваются на out за крайние"""
    have = set(ename(g) for g in els(Grid)); xs = [v for n, v in GX]; ys = [v for n, v in GY]
    for n, v in GX:
        if n not in have: Grid.Create(doc, seg([v, min(ys) - out, 0], [v, max(ys) + out, 0])).Name = n
    for n, v in GY:
        if n not in have: Grid.Create(doc, seg([min(xs) - out, v, 0], [max(xs) + out, v, 0])).Name = n
def build_level(name=u"Отм. 0,000"):
    l = level_at(0.0)
    if l is None or abs(l.ProjectElevation) * FT > 1: Level.Create(doc, 0.0).Name = name

def wall(p, q, t, lv, z0, z1):
    """прямая стена по оси от p до q, низ z0, верх z1"""
    return Wall.Create(doc, seg([p[0], p[1], 0], [q[0], q[1], 0]), t.Id, lv.Id, (z1 - z0) / FT, z0 / FT, False, False)
def wall_profile(points, t, lv):
    """стена по вертикальному контуру: фронтон, вырез под ворота"""
    return Wall.Create(doc, net_list(Curve, ring(points)), t.Id, lv.Id, False)
def slab(t, lv, x0, x1, y0, y1):
    """прямоугольная плита; верх на отметке уровня. Floor.Create появился в Revit 2022"""
    q = ring([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0]])
    if hasattr(Floor, "Create"): return Floor.Create(doc, net_list(CurveLoop, [CurveLoop.Create(net_list(Curve, q))]), t.Id, lv.Id)
    a = CurveArray()
    for g in q: a.Append(g)
    return doc.Create.NewFloor(a, t, lv, False)
