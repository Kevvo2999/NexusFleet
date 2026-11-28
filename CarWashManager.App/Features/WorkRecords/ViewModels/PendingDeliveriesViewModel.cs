using System.Collections.ObjectModel;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.WorkRecords.ViewModels;

public partial class PendingDeliveriesViewModel : ObservableObject
{
    private const string AllCompaniesFilterId =
        "__all_companies__";

    private readonly ICompanyRepository _companyRepository;
    private readonly IWorkRecordRepository _workRecordRepository;

    private readonly List<WorkRecord> _loadedPendingRecords = [];

    public event Action<WorkRecord>? EditRequested;

    public event Action<WorkRecord>? DeliveryRequested;

    public PendingDeliveriesViewModel(
        ICompanyRepository companyRepository,
        IWorkRecordRepository workRecordRepository)
    {
        _companyRepository = companyRepository;
        _workRecordRepository = workRecordRepository;
    }

    public ObservableCollection<Company> Companies { get; } = [];

    public ObservableCollection<WorkRecord> PendingRecords { get; } = [];

    [ObservableProperty]
    public partial Company? SelectedCompany { get; set; }

    [ObservableProperty]
    public partial string SearchText { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool IsBusy { get; set; }

    [ObservableProperty]
    public partial string Message { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial int PendingCount { get; set; }

    [ObservableProperty]
    public partial int VisibleCount { get; set; }

    public bool IsNotBusy =>
        !IsBusy;

    public bool HasMessage =>
        !string.IsNullOrWhiteSpace(Message);

    public bool HasVisibleRecords =>
        VisibleCount > 0;

    public bool ShowEmptyState =>
        !IsBusy && !HasVisibleRecords;

    public bool ShowInlineMessage =>
        HasMessage && HasVisibleRecords;

    public bool IsSearchActive =>
        !string.IsNullOrWhiteSpace(SearchText);

    public bool IsShowingAllCompanies =>
        SelectedCompany?.Id == AllCompaniesFilterId;

    public string EmptyStateTitle
    {
        get
        {
            if (IsSearchActive && PendingCount > 0)
            {
                return "Sin coincidencias";
            }

            return "No hay entregas pendientes";
        }
    }

    public string EmptyStateDescription
    {
        get
        {
            if (IsSearchActive && PendingCount > 0)
            {
                return "Prueba con otra matrícula, empresa, modelo, servicio o trabajador.";
            }

            if (HasMessage)
            {
                return Message;
            }

            return IsShowingAllCompanies
                ? "No existen vehículos pendientes de confirmación."
                : "Esta empresa no tiene vehículos pendientes de confirmación.";
        }
    }

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            Message = string.Empty;

            string selectedCompanyId =
                SelectedCompany?.Id
                ?? AllCompaniesFilterId;

            IReadOnlyList<Company> companies =
                await _companyRepository.GetAllAsync();

            Companies.Clear();
            Companies.Add(CreateAllCompaniesFilter());

            foreach (Company company in companies
                         .Where(company =>
                             !string.IsNullOrWhiteSpace(company.Id))
                         .OrderByDescending(company =>
                             company.IsActive)
                         .ThenBy(company =>
                             company.Name))
            {
                Companies.Add(company);
            }

            SelectedCompany =
                Companies.FirstOrDefault(company =>
                    company.Id == selectedCompanyId)
                ?? Companies[0];

            if (Companies.Count == 1)
            {
                ClearLoadedRecords();

                Message =
                    "No existen empresas registradas para consultar.";

                return;
            }

            await LoadPendingRecordsInternalAsync();
        }
        catch (Exception ex)
        {
            ClearLoadedRecords();

            Message =
                "No se pudieron cargar los vehículos pendientes: " +
                ex.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task LoadPendingRecordsAsync()
    {
        if (IsBusy)
        {
            return;
        }

        if (SelectedCompany is null)
        {
            ClearLoadedRecords();

            Message =
                "Selecciona una empresa para continuar.";

            return;
        }

        try
        {
            IsBusy = true;
            Message = string.Empty;

            await LoadPendingRecordsInternalAsync();
        }
        catch (Exception ex)
        {
            ClearLoadedRecords();

            Message =
                "No se pudieron cargar los vehículos pendientes: " +
                ex.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private void RequestEdit(
        WorkRecord? record)
    {
        if (!ValidatePendingRecord(record))
        {
            return;
        }

        EditRequested?.Invoke(record!);
    }

    [RelayCommand]
    private void RequestDelivery(
        WorkRecord? record)
    {
        if (!ValidatePendingRecord(record))
        {
            return;
        }

        DeliveryRequested?.Invoke(record!);
    }

    partial void OnSelectedCompanyChanged(
        Company? value)
    {
        OnPropertyChanged(
            nameof(IsShowingAllCompanies));

        NotifyEmptyState();

        if (IsBusy || value is null)
        {
            return;
        }

        SearchText = string.Empty;

        LoadPendingRecordsCommand.Execute(null);
    }

    partial void OnSearchTextChanged(
        string value)
    {
        ApplySearchFilter();
        NotifyEmptyState();
    }

    partial void OnIsBusyChanged(
        bool value)
    {
        OnPropertyChanged(
            nameof(IsNotBusy));

        OnPropertyChanged(
            nameof(ShowEmptyState));

        NotifyEmptyState();
    }

    partial void OnMessageChanged(
        string value)
    {
        OnPropertyChanged(
            nameof(HasMessage));

        OnPropertyChanged(
            nameof(ShowInlineMessage));

        NotifyEmptyState();
    }

    partial void OnPendingCountChanged(
        int value)
    {
        NotifyEmptyState();
    }

    partial void OnVisibleCountChanged(
        int value)
    {
        OnPropertyChanged(
            nameof(HasVisibleRecords));

        OnPropertyChanged(
            nameof(ShowEmptyState));

        OnPropertyChanged(
            nameof(ShowInlineMessage));
    }

    private bool ValidatePendingRecord(
        WorkRecord? record)
    {
        if (record is null
            || string.IsNullOrWhiteSpace(record.Id))
        {
            Message =
                "No se seleccionó un vehículo válido.";

            return false;
        }

        if (record.Status !=
            WorkRecord.PendingDeliveryStatus)
        {
            Message =
                "Este vehículo ya no se encuentra pendiente de entrega.";

            return false;
        }

        Message = string.Empty;

        return true;
    }

    private async Task LoadPendingRecordsInternalAsync()
    {
        Company? selectedCompany =
            SelectedCompany;

        if (selectedCompany is null)
        {
            ClearLoadedRecords();
            return;
        }

        IReadOnlyList<WorkRecord> records;

        if (selectedCompany.Id == AllCompaniesFilterId)
        {
            Company[] realCompanies =
                Companies
                    .Where(company =>
                        company.Id != AllCompaniesFilterId
                        && !string.IsNullOrWhiteSpace(company.Id))
                    .ToArray();

            Task<IReadOnlyList<WorkRecord>>[] pendingTasks =
                realCompanies
                    .Select(company =>
                        _workRecordRepository
                            .GetPendingDeliveryByCompanyAsync(
                                company.Id))
                    .ToArray();

            IReadOnlyList<WorkRecord>[] pendingByCompany =
                await Task.WhenAll(pendingTasks);

            records =
                pendingByCompany
                    .SelectMany(companyRecords =>
                        companyRecords)
                    .GroupBy(record =>
                        record.Id)
                    .Select(group =>
                        group.First())
                    .OrderBy(record =>
                        record.ServiceDate)
                    .ThenBy(record =>
                        record.CreatedAt)
                    .ToList();
        }
        else
        {
            records =
                await _workRecordRepository
                    .GetPendingDeliveryByCompanyAsync(
                        selectedCompany.Id);
        }

        _loadedPendingRecords.Clear();
        _loadedPendingRecords.AddRange(records);

        PendingCount =
            _loadedPendingRecords.Count;

        ApplySearchFilter();

        Message =
            PendingCount == 0
                ? IsShowingAllCompanies
                    ? "No existen vehículos pendientes de confirmación."
                    : "No existen vehículos pendientes para esta empresa."
                : string.Empty;
    }

    private void ApplySearchFilter()
    {
        string query =
            SearchText?.Trim()
            ?? string.Empty;

        IEnumerable<WorkRecord> filteredRecords =
            _loadedPendingRecords;

        if (!string.IsNullOrWhiteSpace(query))
        {
            filteredRecords =
                filteredRecords.Where(record =>
                    ContainsText(
                        record.LicensePlate,
                        query)
                    || ContainsText(
                        record.CompanyNameSnapshot,
                        query)
                    || ContainsText(
                        record.VehicleModel,
                        query)
                    || ContainsText(
                        record.VehicleColor,
                        query)
                    || ContainsText(
                        record.Service,
                        query)
                    || ContainsText(
                        record.WorkerNameSnapshot,
                        query));
        }

        PendingRecords.Clear();

        foreach (WorkRecord record in filteredRecords)
        {
            PendingRecords.Add(record);
        }

        VisibleCount =
            PendingRecords.Count;
    }

    private void ClearLoadedRecords()
    {
        _loadedPendingRecords.Clear();
        PendingCount = 0;

        ApplySearchFilter();
    }

    private void NotifyEmptyState()
    {
        OnPropertyChanged(
            nameof(IsSearchActive));

        OnPropertyChanged(
            nameof(EmptyStateTitle));

        OnPropertyChanged(
            nameof(EmptyStateDescription));
    }

    private static Company CreateAllCompaniesFilter()
    {
        return new Company
        {
            Id = AllCompaniesFilterId,
            Name = "Todas las empresas",
            IsActive = true
        };
    }

    private static bool ContainsText(
        string? source,
        string query)
    {
        return !string.IsNullOrWhiteSpace(source)
               && source.Contains(
                   query,
                   StringComparison.OrdinalIgnoreCase);
    }
}