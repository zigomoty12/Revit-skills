# Приёмы Revit API (C#)

Содержание: [единицы](#единицы) · [геометрия](#геометрия) · [пакетное создание](#пакетное-создание) · [размещение на стене](#размещение-на-стене) · [DWG](#dwg) · [облако точек](#облако-точек) · [трубы](#трубы) · [показ результатов](#показ-результатов) · [хранение данных](#хранение-данных)

## Единицы

Revit хранит длины в футах. В Core миллиметры, перевод в одном классе:

```csharp
internal static class U
{
    public const double MmPerFt = 304.8;
    public static double Ft(double mm) => mm / MmPerFt;
    public static double Mm(double ft) => ft * MmPerFt;
}
```

`ElementId.Value` (long) есть в Revit 2024 и новее.

## Геометрия

- **Габарит.** У `BoundingBoxXYZ` бывает собственный `Transform`. Переводите все восемь углов, а не только `Min` и `Max`: после поворота они перестают быть крайними.
- **Тела элемента** лежат внутри `GeometryInstance`; раскрывайте рекурсивно через `GetInstanceGeometry()` и отбрасывайте пустые (`Volume` около нуля).
- **Отметка уровня** с учётом любых базовых точек: временная рабочая плоскость `SketchPlane.Create(doc, level.Id).GetPlane().Origin.Z` в откатываемой транзакции.
- **Связь**: геометрия приходит в координатах её документа, применяйте `RevitLinkInstance.GetTotalTransform()`.

## Пакетное создание

```csharp
using var t = new Transaction(doc, "Моя команда");
t.Start();
t.SetFailureHandlingOptions(t.GetFailureHandlingOptions()
    .SetFailuresPreprocessor(new Quiet(log)).SetClearAfterRollback(true));
foreach (var item in items)
{
    using var sub = new SubTransaction(doc);
    sub.Start();
    try { Create(item); sub.Commit(); }
    catch (Exception ex) when (ex is Autodesk.Revit.Exceptions.ApplicationException or InvalidOperationException)
    {
        if (sub.GetStatus() == TransactionStatus.Started) sub.RollBack();
        problems.Add($"{item.Name}: {ex.Message}");
    }
}
if (t.Commit() != TransactionStatus.Committed) problems.Add("Revit отменил всё целиком.");

sealed class Quiet : IFailuresPreprocessor
{
    private readonly StringBuilder _log;
    public Quiet(StringBuilder log) => _log = log;
    public FailureProcessingResult PreprocessFailures(FailuresAccessor a)
    {
        foreach (FailureMessageAccessor m in a.GetFailureMessages())
        {
            _log.AppendLine($"{m.GetSeverity()}: {m.GetDescriptionText()}");
            if (m.GetSeverity() == FailureSeverity.Warning) a.DeleteWarning(m);
        }
        return FailureProcessingResult.Continue;
    }
}
```

Ловите исключения Revit, а не `Exception`: ошибка в вашем коде не должна выглядеть как «элемент не встал».

## Размещение на стене

Способ зависит от семейства, проверьте его тип размещения до начала:

| Семейство | Вызов |
|---|---|
| на основе стены | `NewFamilyInstance(point, symbol, wall, level, NonStructural)` |
| на основе грани | `NewFamilyInstance(faceReference, point, referenceDirection, symbol)` |
| на уровне | `NewFamilyInstance(point, symbol, level, NonStructural)`, затем `RotateElement` |

- `Reference` грани есть только при `Options.ComputeReferences = true`.
- `referenceDirection` не может совпадать с нормалью: для стены берите `XYZ.BasisZ.CrossProduct(normal)`.
- У стены отбирайте вертикальные плоские грани, параллельные её оси: торцы и откосы иначе выиграют по расстоянию. Сравнивайте нормаль с `wall.Orientation`.
- Сторону стены не угадывайте по расстоянию, если точка на оси. Помогает проба: 50 мм от грани наружу и `doc.GetRoomAtPoint`. Если неясно, спросите пользователя.
- Лицо семейства после `Regenerate` сравните с нормалью (`FacingOrientation`) и при необходимости `flipFacing()`, если `CanFlipFacing`.
- После вставки сверьте `LocationPoint` с расчётом. Допуск 5 мм в плане обычно достаточен.
- Витражи (`CurtainGrid != null`) исключайте.

## DWG

- **Revit при импорте DWG не отдаёт надёжно имена блоков и атрибуты.** Для распознавания блоков попросите DXF (ASCII, 2013 или 2018) и читайте файл сами: имена, слои, handle, атрибуты и кириллица сохраняются. Единицы - в `$INSUNITS`.
- **Положение берите от вставки в модели** (`ImportInstance`), чтобы учесть общие координаты. `GetTotalTransform` обычно верен, но проверяйте: посчитайте, какая доля точек попала в габарит вставки при каждом варианте преобразования, и возьмите лучший.
- Масштаб единиц применяется один раз. Двойное умножение - самая частая причина «всё уехало».
- До массовой расстановки сверьте 2-3 контрольные точки и габарит с моделью. Не сошлось - не размещайте.
- Не отбрасывайте молча неизвестные блоки, внешние ссылки и блоки на листах: показывайте в отчёте с причиной.

## Облако точек

- Фильтр `PointCloudFilterFactory.CreateMultiPlaneFilter` задаётся в координатах **модели**, а точки `GetPoints` приходят в координатах **облака**. Переводите `GetTotalTransform()`: там может быть и масштаб, например из метров.
- Проверяйте это на первом непустом запросе: после перевода точки должны лежать в запрошенном боксе. Сверяйте на малом боксе, в большом подходят оба варианта.
- Запрашивайте вытянутыми боксами до 1 м вдоль элемента. Если вернулось ровно `maxPoints`, выборка обрезана: скажите об этом и увеличьте шаг.
- «Точек нет» означает «не снято», а не «конфликта нет». Это отдельный статус.

## Трубы

- `Pipe.Create`, затем диаметр через `RBS_PIPE_DIAMETER_PARAM`, затем один `Regenerate`.
- Порядок узлов: отводы, переходы, тройники, в конце врезки и приборы. Так трубы подрезаются от середины к краям.
- Отвод: `NewElbowFitting(концы двух труб)`. Конец ищите среди соединителей `ConnectorType.End` по ближайшей точке.
- Врезка: `PlumbingUtils.BreakCurve(doc, pipe.Id, point)` возвращает id второй половины, затем `Regenerate` и `NewTeeFitting(конец, конец, ветка)`. Точку сначала спроецируйте на ось трубы.
- Фитинг встанет, только если он есть в настройках трассировки типа трубы. Перед построением проверьте тип и назовите в сообщении, чего не хватает.
- Размеры фитинга видны только у размещённого экземпляра. Поставьте его в транзакции, прочитайте соединители и откатите.
- Свой тип трубы: `PipeScheduleType` → `PipeSegment` с `MEPSize` (номинал, внутренний, наружный) → `PipeType.Duplicate` → правила `RoutingPreferenceManager`. Старые правила удаляйте с конца.
- Копирование фитингов из шаблона: `ElementTransformUtils.CopyElements` с `IDuplicateTypeNamesHandler`, который оставляет типы проекта.

## Показ результатов

- Отметки: `DirectShape` в категории «Обобщённые модели» с `ApplicationId` плагина и `ApplicationDataId` вида отметки. По ним же удаляйте. Отметки видны на всех видах, поэтому нужна кнопка «Очистить».
- Раскраска: отдельный 3D-вид плагина и `SetElementOverrides`. Чужие виды не трогайте. Перед повторной раскраской сбросьте свои переопределения. Отвяжите шаблон вида (`ViewTemplateId`), иначе стиль не изменится.
- Не гасите полутоном всю остальную модель: тысячи переопределений заметно тормозят.
- На плане: линии детализации и тексты собственного стиля, чтобы потом найти и удалить только своё.
- CSV для русского Excel: UTF-8 с BOM, разделитель `;`, значения, начинающиеся с `=`, `+`, `@`, экранируйте апострофом.

## Хранение данных

- **В модели**: Extensible Storage. Один строковый JSON на `doc.ProjectInformation` для настроек проекта, отдельная запись на элементе для его источника. GUID схемы постоянный; состав полей схемы менять нельзя, поэтому JSON удобнее набора полей. Сначала `Schema.Lookup`, затем `SchemaBuilder`.
- **У пользователя**: `%APPDATA%\<плагин>` для настроек, `%LOCALAPPDATA%\<плагин>\logs` для журналов. Неудачная запись журнала не должна ронять команду.
