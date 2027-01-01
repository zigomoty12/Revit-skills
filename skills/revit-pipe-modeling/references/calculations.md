# Calculations behind the routes

What `rk_core.py` and `rk_piping.py` compute, with the tolerances they use. All of it runs without Revit. Messages are available in Russian and English: `setup(u"Project", lang="en")` in a script, `--lang en` in `offline_check.py`.

## Units and coordinates

- Lengths are millimetres, angles are degrees in the input and radians inside. Revit stores feet: 1 ft = 304.8 mm. Only `xyz()` (point, mm to ft) and `mm()` (ft to mm) convert. Directions go through `vec()` and are never scaled.
- Local coordinates become model coordinates as `W(p) = org + M * p`, where `org` and `M` come from `grid_base()` or stay at the project origin.
- `grid_base(g1, g2, ga)` intersects two grid lines in plan: `t = ((q - p) x s) / (r x s)`, where `p, r` and `q, s` are the start and direction of each line. X points from `g1` to `g2`. If the measured spacing differs from `step` by more than 60 mm, the script stops.

## Rotations

- A rotation is a matrix whose columns are the part axes in model coordinates. `frame(x, y)` keeps `x` and makes `y` perpendicular to it.
- `axis_angle(R)`: `angle = acos((trace(R) - 1) / 2)`, the axis comes from the antisymmetric part of `R`. At 180 degrees that part is zero, so the axis is read from the largest column of `R + I`.
- To turn a placed instance with axes `C` into the target `M`, Revit receives the axis and angle of `M * transpose(C)`.
- `split(M) = (Rz, B)` with `M = Rz * B`. `Rz` is the turn about the vertical that Revit always allows; `B` is the remaining tilt, built into a family variant when Revit refuses to tilt an instance.

## Pipe lengths

Route points lie on pipe axes. Every part takes some length from the pipe:

```
pipe length = axis length - take-off at the start - take-off at the end
```

The take-off is the distance from the part origin to the pipe stop, `reach(key, port)`. It is read from the same connectors the family is built with, so the family and the route cannot disagree. Example: a run of 1000 + 2000 mm with one elbow of take-off 26.5 mm gives 3000 - 2 * 26.5 = 2947 mm of pipe.

The stop is not the end of the socket. With socket depth `T`, the pipe enters the part by `T`; the connector stands at the bottom of the socket.

## Checks before Revit

| Check | Condition |
|---|---|
| Joint | two ends of different owners within 1 mm, normals opposite (dot product below -0.99) |
| Diameter | difference at a joint not above 0.5 mm |
| Turn | 90 degrees at every inner vertex |
| Part on the axis | offset from the segment not above 0.5 mm |
| Room for pipe | at least 10 mm of pipe between two parts |
| Open ends | none, except those listed in `loose` |

## Checks in the model

| Check | Tolerance |
|---|---|
| Equipment nozzle against the input data | 2 mm, otherwise nothing is built |
| Position of a placed part | 0.5 mm |
| Direction of each axis | 0.001 (about 0.06 degrees) |
| Open ends after construction | equal to the number computed before |

## Pipe sizes

`pipe_type(name, {nominal: (outer, inner)}, ...)`. `inner = outer - 2 * wall`. Steel pipe is usually named by nominal bore, plastic pipe by outer diameter: take both values from the standard or the catalogue and do not derive one from the other.

## Not calculated

Hydraulics, pump selection, supports, thermal expansion, slopes and clashes with the building. Results are geometry only; the engineer remains responsible for the design.
