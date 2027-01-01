using Autodesk.Revit.UI;

namespace __NAME__.Revit;

/// <summary>Кнопки на ленте. Ошибка здесь не должна мешать запуску Revit.</summary>
public class App : IExternalApplication
{
    private const string Tab = "__NAME__";

    public Result OnStartup(UIControlledApplication application)
    {
        try
        {
            // вкладку мог создать другой ваш плагин
            try { application.CreateRibbonTab(Tab); }
            catch (Autodesk.Revit.Exceptions.ArgumentException) { }
            RibbonPanel panel = application.GetRibbonPanels(Tab).FirstOrDefault(p => p.Name == "Трубы") ?? application.CreateRibbonPanel(Tab, "Трубы");
            panel.AddItem(new PushButtonData("__NAME__Summary", "Длина\nтруб", typeof(App).Assembly.Location, typeof(SummaryCommand).FullName)
            {
                ToolTip = "Считает длину труб по диаметрам: выделенные или все в модели."
            });
            return Result.Succeeded;
        }
        catch (Exception ex)
        {
            TaskDialog.Show(Tab, "Не удалось создать кнопки:\n" + ex.Message);
            return Result.Failed;
        }
    }

    public Result OnShutdown(UIControlledApplication application) => Result.Succeeded;
}
