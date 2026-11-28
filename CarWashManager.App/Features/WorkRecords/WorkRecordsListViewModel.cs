using System.Collections.ObjectModel;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.WorkRecords.ViewModels;

public partial class WorkRecordsListViewModel : ObservableObject
{
    private const string DailyReportType =
        "Diario";

    private const string PeriodReportType =
        "Por período";

    private readonly ICompanyRepository _companyRepository;
    private readonly IWorkRecordRepository _workRecordRepository;
    private readonly IExcelReportService _excelReportService;

    public event Action<string>? ReportGenerated;

    public event Action<WorkRecord>? CorrectionRequested;

    public WorkRecordsListViewModel(
        ICompanyRepository companyRepository,
        IWorkRecordRepository workRecordRepository,
        IExcelReportService excelReportService)
    {
        _companyRepository = companyRepository;
        _workRecordRepository = workRecordRepository;
        _excelReportService = excelReportService;
    }

    public ObservableCollection<Company> Companies { get; } =
        [];

    public ObservableCollection<WorkRecord> Records { get; } =
        [];

    public IReadOnlyList<string> ReportTypes { get; } =
    [
        DailyReportType,
        PeriodReportType
    ];

    [ObservableProperty]
    public partial Company? SelectedCompany { get; set; }

    [ObservableProperty]
    public partial string? SelectedReportType { get; set; } =
        PeriodReportType;

    [ObservableProperty]
    public partial bool IsDailyReport { get; set; }

    [ObservableProperty]
    public partial bool IsPeriodReport { get; set; } =
        true;

    [ObservableProperty]
    public partial DateTime DailyDate { get; set; } =
        DateTime.Today;

    [ObservableProperty]
    public partial DateTime StartDate { get; set; } =
        new(
            DateTime.Today.Year,
            DateTime.Today.Month,
            1);

    [ObservableProperty]
    public partial DateTime EndDate { get; set; } =
        DateTime.Today;

    [ObservableProperty]
    public partial bool IsBusy { get; set; }

    [ObservableProperty]
    public partial string Message { get; set; } =
        string.Empty;

    /*
     * Estas funciones permanecen desactivadas por defecto.
     * La página las habilita solamente cuando la sesión
     * pertenece a una administradora.
     */
    [ObservableProperty]
    public partial bool CanCorrectDeliveredRecords { get; set; }

    /*
     * La exportación de reportes oficiales también es una
     * función exclusivamente administrativa.
     */
    [ObservableProperty]
    public partial bool CanGenerateExcelReports { get; set; }

    partial void OnSelectedReportTypeChanged(
        string? value)
    {
        IsDailyReport =
            string.Equals(
                value,
                DailyReportType,
                StringComparison.OrdinalIgnoreCase);

        IsPeriodReport =
            !IsDailyReport;

        Message =
            string.Empty;
    }

    public void ConfigureAdministrativeAccess(
        bool hasAdministrativeAccess)
    {
        CanCorrectDeliveredRecords =
            hasAdministrativeAccess;

        CanGenerateExcelReports =
            hasAdministrativeAccess;
    }

    [RelayCommand]
    private async Task LoadCompaniesAsync()
    {
        if (IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            Message = string.Empty;

            string? selectedCompanyId =
                SelectedCompany?.Id;

            IReadOnlyList<Company> companies =
                await _companyRepository.GetAllAsync();

            Companies.Clear();

            foreach (Company company in companies)
            {
                Companies.Add(company);
            }

            if (Companies.Count == 0)
            {
                SelectedCompany = null;
                Records.Clear();

                Message =
                    "No existen empresas registradas.";

                return;
            }

            SelectedCompany =
                Companies.FirstOrDefault(
                    company =>
                        company.Id == selectedCompanyId)
                ?? Companies[0];

            await LoadRecordsInternalAsync();
        }
        catch (Exception ex)
        {
            Records.Clear();

            Message =
                "No se pudo cargar el historial: " +
                ex.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task LoadRecordsAsync()
    {
        if (IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            Message = string.Empty;

            await LoadRecordsInternalAsync();
        }
        catch (Exception ex)
        {
            Records.Clear();

            Message =
                "No se pudieron cargar los registros: " +
                ex.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private void RequestCorrection(
        WorkRecord? record)
    {
        if (!CanCorrectDeliveredRecords)
        {
            Message =
                "Solo la administradora puede corregir registros entregados.";

            return;
        }

        if (record is null
            || string.IsNullOrWhiteSpace(record.Id))
        {
            Message =
                "No se seleccionó un registro válido.";

            return;
        }

        if (!IsDelivered(record))
        {
            Message =
                "Solo pueden corregirse registros que ya fueron entregados.";

            return;
        }

        Message =
            string.Empty;

        CorrectionRequested?.Invoke(
            record);
    }

    [RelayCommand]
    private async Task GenerateExcelAsync()
    {
        if (IsBusy)
        {
            return;
        }

        /*
         * Segunda capa de protección.
         * No basta con esconder el botón en el XAML.
         */
        if (!CanGenerateExcelReports)
        {
            Message =
                "Solo la administradora puede generar reportes Excel.";

            return;
        }

        if (SelectedCompany is null)
        {
            Message =
                "Selecciona una empresa.";

            return;
        }

        (DateTime reportStartDate, DateTime reportEndDate) =
            GetSelectedDateRange();

        if (reportEndDate < reportStartDate)
        {
            Message =
                "La fecha final no puede ser anterior a la fecha inicial.";

            return;
        }

        try
        {
            IsBusy = true;
            Message = "Generando reporte...";

            IReadOnlyList<WorkRecord> records =
                await _workRecordRepository
                    .GetByCompanyAndDateRangeAsync(
                        SelectedCompany.Id,
                        reportStartDate,
                        reportEndDate);

            /*
             * El reporte oficial contiene únicamente vehículos
             * entregados y firmados. Los pendientes permanecen
             * visibles solamente dentro de la aplicación.
             */
            List<WorkRecord> deliveredRecords =
                records
                    .Where(IsDelivered)
                    .OrderBy(
                        record =>
                            record.ServiceDate)
                    .ThenBy(
                        record =>
                            record.CreatedAt)
                    .ToList();

            if (deliveredRecords.Count == 0)
            {
                Message =
                    IsDailyReport
                        ? "No existen vehículos entregados para el día seleccionado."
                        : "No existen vehículos entregados en el período seleccionado.";

                return;
            }

            string filePath =
                await _excelReportService
                    .GenerateCompanyReportAsync(
                        SelectedCompany,
                        deliveredRecords,
                        reportStartDate,
                        reportEndDate);

            Message =
                IsDailyReport
                    ? "Reporte diario generado correctamente."
                    : "Reporte por período generado correctamente.";

            ReportGenerated?.Invoke(
                filePath);
        }
        catch (Exception ex)
        {
            Message =
                "No se pudo generar el reporte: " +
                ex.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }

    private async Task LoadRecordsInternalAsync()
    {
        Records.Clear();

        if (SelectedCompany is null)
        {
            Message =
                "Selecciona una empresa.";

            return;
        }

        (DateTime reportStartDate, DateTime reportEndDate) =
            GetSelectedDateRange();

        if (reportEndDate < reportStartDate)
        {
            Message =
                "La fecha final no puede ser anterior a la fecha inicial.";

            return;
        }

        IReadOnlyList<WorkRecord> records =
            await _workRecordRepository
                .GetByCompanyAndDateRangeAsync(
                    SelectedCompany.Id,
                    reportStartDate,
                    reportEndDate);

        foreach (WorkRecord record in records)
        {
            Records.Add(record);
        }

        Message =
            Records.Count == 0
                ? IsDailyReport
                    ? "No existen registros para el día seleccionado."
                    : "No existen registros en el período seleccionado."
                : $"{Records.Count} registro(s) encontrado(s).";
    }

    private (DateTime Start, DateTime End)
        GetSelectedDateRange()
    {
        if (IsDailyReport)
        {
            DateTime selectedDate =
                DailyDate.Date;

            return (
                selectedDate,
                selectedDate);
        }

        return (
            StartDate.Date,
            EndDate.Date);
    }

    private static bool IsDelivered(
        WorkRecord record)
    {
        if (record.Status ==
            WorkRecord.DeliveredStatus)
        {
            return true;
        }

        if (record.Status ==
            WorkRecord.PendingDeliveryStatus)
        {
            return false;
        }

        /*
         * Compatibilidad con registros antiguos que todavía
         * no tengan el campo status, pero sí datos de entrega.
         */
        return record.DeliveredAt.HasValue
            || record.SignedAt.HasValue
            || !string.IsNullOrWhiteSpace(
                record.SignatureImageBase64)
            || !string.IsNullOrWhiteSpace(
                record.SignedByName);
    }
}