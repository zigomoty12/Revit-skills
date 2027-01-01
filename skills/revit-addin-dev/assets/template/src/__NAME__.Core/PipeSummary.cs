namespace __NAME__.Core;

/// <summary>Pipe in millimetres, free of Revit types.</summary>
public readonly record struct PipeItem(long Id, double DiameterMm, double LengthMm);

public sealed record SummaryRow(double DiameterMm, int Count, double LengthM);

/// <summary>Sample calculation: total pipe length per diameter. Diameters are rounded to 0.1 mm before grouping, because converted feet are never exact.</summary>
public static class PipeSummary
{
    public static List<SummaryRow> Build(IEnumerable<PipeItem> pipes) =>
        pipes.GroupBy(p => Math.Round(p.DiameterMm, 1)).OrderBy(g => g.Key)
            .Select(g => new SummaryRow(g.Key, g.Count(), g.Sum(p => p.LengthMm) / 1000)).ToList();
}
