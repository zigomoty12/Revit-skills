using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Plumbing;
using Autodesk.Revit.UI;
using __NAME__.Core;

namespace __NAME__.Revit;

/// <summary>Образец команды: прочитать модель → посчитать в Core → показать. Модель не меняет.</summary>
[Transaction(TransactionMode.Manual)]
public class SummaryCommand : IExternalCommand
{
    private const double MmPerFt = 304.8;

    public Result Execute(ExternalCommandData commandData, ref string message, ElementSet elements)
    {
        UIDocument? ui = commandData.Application.ActiveUIDocument;
        if (ui == null || ui.Document.IsFamilyDocument)
        {
            TaskDialog.Show("__NAME__", "Откройте проект.");
            return Result.Cancelled;
        }

        try
        {
            Document doc = ui.Document;
            List<Pipe> pipes = ui.Selection.GetElementIds().Select(doc.GetElement).OfType<Pipe>().ToList();
            if (pipes.Count == 0) pipes = new FilteredElementCollector(doc).OfClass(typeof(Pipe)).Cast<Pipe>().ToList();

            List<SummaryRow> rows = PipeSummary.Build(pipes.Select(p => new PipeItem(
                p.Id.Value, p.Diameter * MmPerFt, ((LocationCurve)p.Location).Curve.Length * MmPerFt)));
            TaskDialog.Show("__NAME__", rows.Count == 0 ? "Труб нет." : string.Join("\n", rows.Select(r => $"Ду{r.DiameterMm:0.#}: {r.LengthM:0.0} м, {r.Count} шт.")));
            return Result.Succeeded;
        }
        catch (Autodesk.Revit.Exceptions.OperationCanceledException) { return Result.Cancelled; } // пользователь нажал Esc
        catch (Exception ex) { message = ex.Message; return Result.Failed; }
    }
}
