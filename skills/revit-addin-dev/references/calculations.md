# Calculations in an add-in

## Where they live

Put every formula in the Core project: no Revit references, millimetres in, plain results out. The Revit project only reads the model, calls Core and shows or writes the result. Core can then be tested in seconds and reused when the Revit version changes.

## Units

- Convert once, at the border: 1 ft = 304.8 mm, 1 ft2 = 0.09290304 m2, 1 ft3 = 0.028316846592 m3. Name the unit in the identifier: `LengthMm`, `FlowLps`.
- Electrical values need care: Revit stores voltage and power in feet-based internal units. Use `UnitUtils.ConvertFromInternalUnits(value, UnitTypeId.Volts)` and never a hand-made factor.
- Converted values are never exact. Round before grouping or comparing: 50.00001 mm and 50 mm are the same pipe.

## Standards

- Write the clause next to the formula: `// SP 30.13330.2020, 5.7, formula (7)`. Keep the edition and the amendments in one constant shown in the report.
- Separate what the standard requires from what the add-in chose: "fill ratio limit 0.6 is a default of the add-in, not a requirement".
- Generate large tables with a script from the text of the standard, keep the script, do not edit the result by hand.
- State the range of validity and stop outside it. Extrapolation must be a visible warning, never silent.

## Tests

- At least one worked example from the standard or a manual calculation per formula.
- Boundaries: zero items, the exact edge of a table, values just outside it.
- Invariants: symmetry, independence of the order of input, totals equal to the sum of rows.
- Geometry tests on all axis directions and a few arbitrary rotations. Code that only works along +X passes a simple example.

## Result

Show the input data, intermediate values, the clause, the result and the assumptions. An engineer must be able to repeat the calculation by hand from the report.
