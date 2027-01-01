using __NAME__.Core;
using Xunit;

public class PipeSummaryTests
{
    [Fact]
    public void Groups_by_diameter_and_sums_length_in_metres()
    {
        List<SummaryRow> r = PipeSummary.Build(new[] { new PipeItem(1, 50.0, 1500), new PipeItem(2, 32.0, 400), new PipeItem(3, 50.00001, 500) });
        Assert.Equal(new[] { 32.0, 50.0 }, r.Select(x => x.DiameterMm));
        Assert.Equal(2, r[1].Count);
        Assert.Equal(2.0, r[1].LengthM, 6);
    }
}
