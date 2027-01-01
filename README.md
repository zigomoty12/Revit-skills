# Скиллы для Revit

**Русский** | [English](README.en.md)

![Revit 2025 | 2026](https://img.shields.io/badge/Revit-2025%20%7C%202026-1f6feb) ![Python](https://img.shields.io/badge/Dynamo-CPython3-3776ab) ![C#](https://img.shields.io/badge/C%23-.NET%208-512bd4) [![MIT](https://img.shields.io/badge/license-MIT-2ea043)](LICENSE)

Инструкции, скрипты и заготовки, с которыми ИИ-агент работает в Autodesk Revit: пишет скрипты Dynamo, строит обвязку труб с семействами и создаёт плагины на C#. Собраны инженером-проектировщиком из реальных задач.

Подходит для Claude и других агентов, понимающих формат `SKILL.md`.

## Что внутри

| Скилл | Что делает | Пример запроса |
|---|---|---|
| [revit-dynamo-scripts](skills/revit-dynamo-scripts/SKILL.md) | Пишет скрипты на Python и отдаёт готовый файл `.dyn` | «Построй оси, стены и плиту по этому плану» |
| [revit-pipe-modeling](skills/revit-pipe-modeling/SKILL.md) | Создаёт семейства и обвязку труб, проверяет трассу до запуска Revit | «Сделай обвязку насосной по чертежу, трубы НПВХ d50» |
| [revit-addin-dev](skills/revit-addin-dev/SKILL.md) | Создаёт плагины на C# | «Нужен плагин, который ставит розетки по блокам из DWG» |

## Трасса проверяется до Revit

Расчёт находит открытые концы, разные диаметры и места, где между деталями не остаётся трубы. Ниже пример из репозитория: ёмкость, насос, арматура и два выпуска.

<img src="docs/route-example.svg" alt="Аксонометрия примера: всас и напор насоса с арматурой и двумя выпусками" width="560">

Повторить у себя (нужен Python 3.9 или новее, Revit не нужен):

```
cd skills/revit-pipe-modeling
python scripts/offline_check.py scripts/rk_core.py scripts/rk_family.py scripts/rk_piping.py assets/example_catalog.py --svg trassa.svg
```

## Установка

**Claude**: заархивируйте папку нужного скилла из `skills/` в zip и загрузите в настройках, в разделе скиллов.

**Claude Code**:

```
/plugin marketplace add zigomoty12/Revit-skills
/plugin install revit-skills@revit-skills
```

**Другие агенты**: скопируйте папку скилла туда, где агент ищет скиллы.

## Версии Revit

| Revit | Скрипты | Плагины |
|---|---|---|
| **2025, 2026** | встроенный CPython3, без пакетов | .NET 8 |
| 2021, 2022 | IronPython 2.7, сборка с `--revit 2021` или `2022` | не поддерживаются |

## Состояние

Версия 0.2, ранняя. Расчётная часть закрыта тестами, расстановка и трубы проверены на макете Revit API. **Запуск этой версии в самом Revit ещё предстоит.** Работайте на копии модели, а текст журнала присылайте в Issues.

Размеры деталей в примерах условные. За нормы, подбор оборудования и документацию отвечает проектировщик.

## Как дополнять

1. Новый скилл - папка в `skills/` с файлом `SKILL.md`. В `description` пишите, что он делает и при каких словах пользователя нужен.
2. Найденную ошибку Revit добавляйте в `references/pitfalls.md` или `api-recipes.md` вместе с причиной.
3. Не выкладывайте модели, чертежи, имена объектов и заказчиков, ключи.
4. Перед отправкой: `python tools/check.py`.

`rk_core.py` и `make_dyn.py` лежат в двух скиллах. Правьте их в `revit-dynamo-scripts`, затем `python tools/check.py --fix`.

## Лицензия

[MIT](LICENSE). Revit и Dynamo - торговые марки Autodesk, проект с Autodesk не связан.
