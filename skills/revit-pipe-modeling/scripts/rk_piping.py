# rk_piping: pipe routes with fittings - calculation, check without Revit, construction in the model. Needs rk_core and rk_family.
# Revit does not choose the fittings: every part is placed exactly, then coinciding connectors are joined.

EQ = {}; EQ_ORDER = []      # equipment: mark -> (family key, insertion point, rotation matrix)
BASE = [[0.0, 0.0, 0.0], ID] # link to the model grids: origin and rotation
def set_base(org, M=ID): BASE[0] = org; BASE[1] = M
def W(p):
    """local point -> model point, mm"""
    return add(BASE[0], app3(BASE[1], p))

def equip(mark, key, x, y, angle=0.0, z=0.0, center=(0.0, 0.0)):
    """place equipment, angle in degrees. center: centre of the outline in family axes, when x, y refer to the centre"""
    M = rot_z(angle); o = app3(M, [center[0], center[1], 0.0]); EQ[mark] = (key, [x - o[0], y - o[1], float(z)], M); EQ_ORDER.append(mark)

class Route(object):
    """a set of pipe runs. elbows, tees: {d: family key}. Elbow ports face -X and +Y, tee ports face -X, +X and +Y"""
    def __init__(self, elbows, tees):
        self.elbows = elbows; self.tees = tees; self.I = []; self.T = []; self.noz = []; self.open_ok = []; self.bad = []; self.cache = {}
    def ports(self, key):
        if key not in self.cache: self.cache[key] = ports(key)
        return self.cache[key]
    def reach(self, key, n=0):
        """take-off: distance from the part origin to the pipe stop at port n, mm"""
        return dist(self.ports(key)[n][0], [0, 0, 0])
    def put(self, key, o, x, y): self.I.append((key, [float(a) for a in o], frame(x, y)))
    def nozzle(self, mark, what, d=None):
        """equipment nozzle by name: (point, outward normal). Remembered and compared with the model before building"""
        key, o, M = EQ[mark]; c = [q for q in self.ports(key) if q[3] == what]
        if not c: raise Exception(tx(u"%s: нет патрубка «%s», есть: %s", u"%s: no nozzle \"%s\", available: %s") % (mark, what, u", ".join([u"%s" % q[3] for q in self.ports(key)])))
        p, n, dn, nm = c[0]; p = add(o, app3(M, p)); n = app3(M, n)
        if d and abs(dn - d) > 0.5: self.bad.append(tx(u"%s, %s: патрубок d%g, труба d%g", u"%s, %s: nozzle d%g, pipe d%g") % (mark, what, dn, d))
        self.noz.append((mark, what, p, n, dn)); return p, n
    def adapter(self, key, nz):
        """adapter on nozzle nz = nozzle(...): port 0 faces the pipe (-X), port 1 the nozzle (+X). Returns the pipe start"""
        p, n = nz; a, b = self.ports(key)[0][0], self.ports(key)[1][0]; o = add(p, n, b[0]); self.put(key, o, neg(n), Z if abs(n[2]) < 0.5 else X); return add(o, n, -a[0])
    def tee(self, d, o, run, branch): self.put(self.tees[d], o, run, branch)
    def side(self, d, o, direction):
        """branch port of a tee standing at o: the adjoining pipe starts here"""
        k = self.tees[d]; u = unit(direction); return add(o, u, self.reach(k, 2))
    def run(self, system, name, d, P, items=(), loose=()):
        """polyline P along pipe axes, with an elbow at every inner vertex.
        items: (key, segment index, point, branch direction or None) - valves and tees on straight segments;
        loose: ends left open on purpose (0 - start, 1 - end).
        Pipe length = axis length minus the take-offs of the parts at both ends"""
        P = [[float(a) for a in p] for p in P]; n = len(P); D = []
        for i in range(n - 1):
            if dist(P[i], P[i + 1]) < 1: raise Exception(tx(u"%s: точки %d и %d совпадают", u"%s: points %d and %d coincide") % (name, i, i + 1))
            D.append(unit(add(P[i + 1], P[i], -1)))
        k = self.elbows[d]; q = self.reach(k)
        for i in range(1, n - 1):
            if abs(dot(D[i - 1], D[i])) > 1e-6: self.bad.append(tx(u"%s: в точке %d поворот не 90 градусов", u"%s: the turn at point %d is not 90 degrees") % (name, i))
            self.put(k, P[i], D[i - 1], D[i])
        for i in range(n - 1):
            a = add(P[i], D[i], q) if i else P[i]; b = add(P[i + 1], D[i], -q) if i < n - 2 else P[i + 1]
            for key, j, p, br in sorted([t for t in items if t[1] == i], key=lambda t: dot(add(t[2], P[i], -1), D[i])):
                p = [float(c) for c in p]; off = add(add(p, P[i], -1), D[i], -dot(add(p, P[i], -1), D[i]))
                if math.sqrt(dot(off, off)) > 0.5: self.bad.append(tx(u"%s: %s стоит не на оси отрезка %d", u"%s: %s is off the axis of segment %d") % (name, key, i))
                self.put(key, p, D[i], br or (Z if abs(D[i][2]) < 0.5 else X))
                self.pipe(system, name, d, a, add(p, D[i], -self.reach(key, 0)), D[i]); a = add(p, D[i], self.reach(key, 1))
            self.pipe(system, name, d, a, b, D[i])
        for e in loose: self.open_ok.append(P[-1] if e else P[0])
    def pipe(self, system, name, d, a, b, u):
        L = dot(add(b, a, -1), u)
        if L < 10.0: self.bad.append(tx(u"%s: между деталями у точки %s остаётся %.0f мм трубы", u"%s: between the parts near %s only %.0f mm of pipe is left") % (name, [int(round(c)) for c in a], L))
        else: self.T.append((system, name, float(d), a, b))
    def ends(self):
        """every connectable end in route axes: (owner, point, outward normal, d)"""
        C = []
        for n, (k, o, M) in enumerate(self.I): C += [((tx(u"деталь", u"part"), n), add(o, app3(M, p)), app3(M, v), d) for p, v, d, nm in self.ports(k)]
        for n, (s, nm, d, a, b) in enumerate(self.T): u = unit(add(b, a, -1)); C += [((tx(u"труба", u"pipe"), n), a, neg(u), d), ((tx(u"труба", u"pipe"), n), b, u, d)]
        return C + [((tx(u"патрубок", u"nozzle"), n), p, v, d) for n, (m, w, p, v, d) in enumerate(self.noz)]
    def check(self):
        """(open ends, issues) without touching Revit: joints must coincide, face each other and have equal diameters"""
        C = self.ends(); bad = list(self.bad); joints, free = pair(C); opened = []
        for i, j in joints:
            if abs(C[i][3] - C[j][3]) > 0.5: bad.append(tx(u"разные диаметры d%g и d%g в точке %s", u"different diameters d%g and d%g at %s") % (C[i][3], C[j][3], [int(round(a)) for a in C[i][1]]))
        for i in free:
            if not [p for p in self.open_ok if dist(p, C[i][1]) < 1.0]: opened.append((C[i][0][0], [int(round(a)) for a in C[i][1]], C[i][3]))
        return opened, bad

def pair(C):
    """pairs of ends that coincide within 1 mm and face each other. One owner never joins itself. C: (owner, point, normal, ...)"""
    free = list(range(len(C))); J = []; alone = []
    while free:
        i = free.pop(0); j = [q for q in free if C[q][0] != C[i][0] and dist(C[q][1], C[i][1]) < 1.0 and dot(C[q][2], C[i][2]) < -0.99]
        if j: free.remove(j[0]); J.append((i, j[0]))
        else: alone.append(i)
    return J, alone

# ================= CONSTRUCTION IN THE MODEL =================
def tag(): return PRE + u"труба: "           # start of the Comments value of everything build_route places
def place_equipment():
    """places the EQ equipment; items already placed are recognised by Comments and left alone"""
    L = loaded(); lv = level_at(); done = [note(e) for e in els(FamilyInstance)]; ok = was = 0; bad = []
    for m in EQ_ORDER:
        key, o, M = EQ[m]
        if PRE + m in done: was += 1; continue
        s = pick_symbol(FAM[key][0], L)
        if s is None: bad.append(FAM[key][0]); continue
        e = place(W(o), s, lv)
        if not set_place(e, W(o), mul(BASE[1], M)): log(u"  проверьте положение: " + m)
        set_note(e, PRE + m)
        try: e.get_Parameter(BuiltInParameter.ALL_MODEL_MARK).Set(m)
        except Exception: pass
        ok += 1
    log(u"  поставлено оборудования: %d, уже стояло: %d" % (ok, was))
    if bad: log(u"  нет семейств, сначала запустите их создание: " + u", ".join(sorted(set(bad))))

def cons(e):
    """element connectors: (owner id, point, outward normal, connector)"""
    m = e.ConnectorManager if isinstance(e, Pipe) else (e.MEPModel.ConnectorManager if e.MEPModel is not None else None); r = []
    if m is not None:
        for c in m.Connectors:
            try: r.append((e.Id, mm(c.Origin), raw(c.CoordinateSystem.BasisZ), c))
            except Exception: pass
    return r

def pipe_type(name, sizes, rules=()):
    """pipe type with its own size table. sizes: {nominal d: (outer, inner)}, mm; rules: (RoutingPreferenceRuleGroupType name, {d: family key})"""
    nm = PRE + name; old = named(PipeType, nm)
    if old is not None: return old
    base = els(PipeType)
    if not base: raise Exception(u"в проекте нет ни одного типа труб, создавать не из чего")
    m = named(Material, nm); mid = m.Id if m is not None else Material.Create(doc, nm)
    sc = named(PipeScheduleType, nm) or PipeScheduleType.Create(doc, nm); L = List[MEPSize]()
    for d in sorted(sizes): L.Add(MEPSize(d / FT, sizes[d][1] / FT, sizes[d][0] / FT, True, True))
    sg = PipeSegment.Create(doc, mid, sc.Id, L); pt = base[0].Duplicate(nm); rm = pt.RoutingPreferenceManager; G = RoutingPreferenceRuleGroupType
    for g in (G.Segments, G.Elbows, G.Junctions, G.Unions, G.Caps, G.Transitions):
        for i in range(rm.GetNumberOfRules(g) - 1, -1, -1): rm.RemoveRule(g, i)
    r = RoutingPreferenceRule(sg.Id, nm); r.AddCriterion(PrimarySizeCriterion.All()); rm.AddRule(G.Segments, r); L0 = loaded()
    for g, keys in rules:
        for d in sorted(keys):
            try: r = RoutingPreferenceRule(pick_symbol(FAM[keys[d]][0], L0).Id, u"d%g" % d); r.AddCriterion(PrimarySizeCriterion(d / FT, d / FT)); rm.AddRule(getattr(G, g), r)
            except Exception as x: log(u"  правило подбора %s d%g не записано: %s" % (g, d, err(x)))
    return pt

def systems(S):
    """S: {key: (name, (r, g, b))}; returns {key: piping system type}"""
    R = {}
    for s in S:
        q = named(PipingSystemType, PRE + S[s][0])
        if q is None:
            q = PipingSystemType.Create(doc, MEPSystemClassification.OtherPipe, PRE + S[s][0])
            try: q.LineColor = Color(*S[s][1])
            except Exception as x: log(u"  цвет системы не задан: " + err(x))
        R[s] = q
    return R

def find_variants(I, L, lv):
    """Revit does not always allow tilting an instance. Tries it in a transaction that is rolled back; if refused,
    makes a family variant with the rotation baked in for every tilt. Returns [(family name, matrix)] or None"""
    tilt = {}; t = Transaction(doc, PROJECT + u": проверка поворота"); t.Start()
    for k, o, M in I:
        c = FAM[k][1]
        if c in tilt or abs(M[2][2]) > 0.99: continue
        try: tilt[c] = set_place(place(o, pick_symbol(FAM[k][0], L), lv), o, M)
        except Exception: tilt[c] = False
    t.RollBack(); R = []; tpl = None; made = {}; new = 0
    for k, o, M in I:
        Rz, B = split(M)
        if tilt.get(FAM[k][1], True): R.append((FAM[k][0], M)); continue
        if max(dist(B[i], ID[i]) for i in range(3)) < 1e-6: R.append((FAM[k][0], Rz)); continue
        q = (k, str(B))
        if q not in made:
            made[q] = u"_полож. " + u"".join([u"%s%s" % (u"-" if r[i] < -0.5 else u"+", u"XYZ"[i]) for r in B[:2] for i in range(3) if abs(r[i]) > 0.5])
            if FAM[k][0] + made[q] not in L:
                tpl = tpl or find_template()
                if not tpl or not make(k, tpl, out_dir(), True, B, made[q]): log(u"Повёрнутый вариант не создан, расстановка остановлена"); return None
                new += 1
        R.append((FAM[k][0] + made[q], Rz))
    if made: log(u"Наклон деталей недоступен, повёрнутых вариантов: %d, из них новых: %d" % (len(made), new))
    return R

def build_route(R, S, make_type, again=False, existing=False):
    """builds the routes R. S: systems for systems(); make_type: function returning the pipe type;
    again=True: delete what the previous run built; existing=True: assign to the first project phase"""
    opened, bad = R.check()
    if opened or bad: log(tx(u"Трасса не сходится, модель не изменена:", u"The route does not close, the model is unchanged:")); [log(u"  " + b) for b in bad]; [log(tx(u"  открытый конец: %s %s d%g", u"  open end: %s %s d%g") % q) for q in opened]; return False
    old = [e for e in els(Pipe) + els(FamilyInstance) if note(e).startswith(tag())]
    if old and not again: log(u"Трубы этого скрипта уже есть (%d эл.), ничего не изменено. Чтобы проложить заново, поставьте again=True." % len(old)); return False
    lv = level_at(); eq = dict((note(e)[len(PRE):], e) for e in els(FamilyInstance) if note(e).startswith(PRE) and not note(e).startswith(tag()))
    # the equipment may have been moved after it was placed
    for m, w, p, n, dn in R.noz:
        d = min([dist(q[1], W(p)) for q in (cons(eq[m]) if m in eq else [])] or [1e9])
        if d > 2: bad.append(u"%s, %s: %s" % (m, w, tx(u"нет в модели", u"not in the model") if m not in eq else tx(u"патрубок сдвинут на %.0f мм", u"nozzle is off by %.0f mm") % d))
    if bad: log(tx(u"Оборудование стоит не там, где в исходных данных, трубы не построены:", u"Equipment is not where the input data puts it, no pipes built:")); [log(u"  " + b) for b in bad]; return False
    L = loaded(); miss = sorted(set(FAM[k][0] for k, o, M in R.I if FAM[k][0] not in L))
    if miss: log(u"Сначала создайте семейства. Нет: " + u", ".join(miss)); return False
    I = [(k, W(o), mul(BASE[1], M)) for k, o, M in R.I]; V = find_variants(I, L, lv)
    if V is None: return False
    L = loaded(); t = Transaction(doc, PROJECT + u": трубы"); t.Start(); N = []; fail = 0; LEN = {}
    try:
        for e in old: doc.Delete(e.Id)
        pt = make_type(); ST = systems(S); doc.Regenerate()
        for (k, o, M), (nm, Q) in zip(I, V):
            try:
                e = place(o, pick_symbol(nm, L), lv); N.append(e); set_note(e, tag() + k)
                if not set_place(e, o, Q): fail += 1; log(u"Проверьте положение: %s, id %s" % (nm, e.Id))
            except Exception as x: fail += 1; log(u"Не размещено: %s (%s)" % (nm, err(x)))
        for s, n, d, a, b in R.T:
            try:
                p = Pipe.Create(doc, ST[s].Id, pt.Id, lv.Id, xyz(W(a)), xyz(W(b))); N.append(p); p.get_Parameter(BuiltInParameter.RBS_PIPE_DIAMETER_PARAM).Set(d / FT)
                set_note(p, tag() + n); LEN[(s, d)] = LEN.get((s, d), 0.0) + dist(a, b) / 1000.0
            except Exception as x: fail += 1; log(u"Труба не построена: %s (%s)" % (n, err(x)))
        doc.Regenerate(); C = []
        for m in sorted(set(q[0] for q in R.noz)): C += cons(eq[m])
        ne = len(C)
        for e in N: C += cons(e)
        J, alone = pair(C)
        for i, j in J:
            try:
                if not C[i][3].IsConnectedTo(C[j][3]): C[i][3].ConnectTo(C[j][3])
            except Exception as x: fail += 1; log(u"Стык не соединён, точка %s (%s)" % ([int(round(q)) for q in C[i][1]], err(x)))
        if existing and doc.Phases.Size > 1:
            for e in N:
                try: e.get_Parameter(BuiltInParameter.PHASE_CREATED).Set(list(doc.Phases)[0].Id)
                except Exception: pass
        if t.Commit() != TransactionStatus.Committed: log(u"Revit отменил прокладку труб"); return False
        for s, d in sorted(LEN): log(tx(u"%s, d%g: %.1f м", u"%s, d%g: %.1f m") % (S[s][0], d, LEN[(s, d)]))
        ends = [[int(round(a)) for a in C[i][1]] for i in alone if i >= ne]
        log(tx(u"Деталей: %d, труб: %d, стыков: %d, открытых концов: %d (ожидается %d), замечаний: %d", u"Parts: %d, pipes: %d, joints: %d, open ends: %d (expected %d), issues: %d") % (len(I), len(R.T), len(J), len(ends), len(R.open_ok), fail))
        if len(ends) != len(R.open_ok): log(tx(u"  открытые концы: %s", u"  open ends: %s") % ends[:8])
        return fail == 0 and len(ends) == len(R.open_ok)
    except Exception as x:
        n = trace_lines()
        if not t.HasEnded(): t.RollBack()
        log(u"ОШИБКА, модель не изменена: %s (строки %s)" % (err(x), n)); return False
