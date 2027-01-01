# Пример: коробка здания 12 x 6 м по осям. Запуск: Dynamo, открыть .dyn, нажать "Запустить".
setup(u"Пример")

# ---------------- ИСХОДНЫЕ ДАННЫЕ, мм ----------------
# Ноль: пересечение осей 1 и А, X - к оси 3, Y - к оси Б, Z = 0 - чистый пол
GX = ((u"1", 0.0), (u"2", 6000.0), (u"3", 12000.0))
GY = ((u"А", 0.0), (u"Б", 6000.0))
T_WALL, H_WALL, T_FLOOR = 150.0, 4200.0, 200.0
GATE = (1500.0, 4500.0, 3000.0)          # ворота в торце на оси 3: от, до, высота
# ------------------------------------------------------
LX, LY = GX[-1][1], GY[-1][1]

def walls():
    lv = level_at(); t = layer_type(WallType, u"Сэндвич-панель 150", T_WALL); h = T_WALL / 2.0
    x0, x1, y0, y1 = -h, LX + h, -h, LY + h
    wall([x0, y0], [x1, y0], t, lv, 0.0, H_WALL); wall([x1, y1], [x0, y1], t, lv, 0.0, H_WALL); wall([x0, y1], [x0, y0], t, lv, 0.0, H_WALL)
    p = [(y0, 0), (GATE[0], 0), (GATE[0], GATE[2]), (GATE[1], GATE[2]), (GATE[1], 0), (y1, 0), (y1, H_WALL), (y0, H_WALL)]
    wall_profile([[x1, y, z] for y, z in p], t, lv)
def floor(): slab(layer_type(FloorType, u"Плита 200", T_FLOOR), level_at(), 0.0, LX, 0.0, LY)

def run():
    if not check_grids(GX, GY): return
    if not step(u"уровень", build_level): return
    step(u"оси", lambda: build_grids(GX, GY))
    for name, fn, cls in ((u"стены", walls, Wall), (u"пол", floor, Floor)):
        if mine(cls): log(name + u": уже есть, не трогаю")
        else: step(name, fn)

OUT = main(run)
