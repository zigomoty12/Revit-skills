# Revit skills

[Русский](README.md) | **English**

Instructions, scripts and templates that let an AI agent work in Autodesk Revit: write Dynamo scripts, build piping with its families, and create C# add-ins. Put together by a building services engineer from real design tasks. Works with Claude and other agents that understand the `SKILL.md` format.

| Skill | What it does | Example request |
|---|---|---|
| [revit-dynamo-scripts](skills/revit-dynamo-scripts/SKILL.md) | Writes Python scripts and delivers a ready `.dyn` file | "Build grids, walls and a slab from this plan" |
| [revit-pipe-modeling](skills/revit-pipe-modeling/SKILL.md) | Creates families and piping, checks the route before Revit is started | "Model the pump station piping from this drawing" |
| [revit-addin-dev](skills/revit-addin-dev/SKILL.md) | Creates C# add-ins | "I need an add-in that places sockets from DWG blocks" |

## Language

The skill instructions are in Russian; agents follow them in any language. The calculation part is in English: [pipe routes](skills/revit-pipe-modeling/references/calculations.md), [add-ins](skills/revit-addin-dev/references/calculations.md). Calculation messages switch to English with `--lang en` in `offline_check.py` or `lang="en"` in `setup()`.

## Try it without Revit

Python 3.9 or newer:

```
cd skills/revit-pipe-modeling
python scripts/offline_check.py scripts/rk_core.py scripts/rk_family.py scripts/rk_piping.py assets/example_catalog.py --svg route.svg --lang en
```

## Install

**Claude Code**:

```
/plugin marketplace add zigomoty12/Revit-skills
/plugin install revit-skills@revit-skills
```

**Claude**: zip a folder from `skills/` and upload it in the skills section of the settings.

## Status

Version 0.2, early. Targets Revit 2025 and 2026; scripts also build for 2021 and 2022. Calculations are covered by tests, placement and piping were run against a mock of the Revit API. **This version has not yet been run in Revit itself.** Work on a copy of your model and report the log in Issues.

Part sizes in the examples are nominal. The engineer remains responsible for standards, equipment selection and documentation.

## License

[MIT](LICENSE). Revit and Dynamo are trademarks of Autodesk; this project is not affiliated with Autodesk.
