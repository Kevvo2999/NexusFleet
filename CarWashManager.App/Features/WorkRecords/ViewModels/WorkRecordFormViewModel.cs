using System.Collections.ObjectModel;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.WorkRecords.ViewModels;

public partial class WorkRecordFormViewModel : ObservableObject
{
    private readonly ICompanyRepository _companyRepository;
    private readonly IWorkerRepository _workerRepository;
    private readonly IWorkRecordRepository _workRecordRepository;

    public event Action? RecordSaved;

    public WorkRecordFormViewModel(
        ICompanyRepository companyRepository,
        IWorkerRepository workerRepository,
        IWorkRecordRepository workRecordRepository)
    {
        _companyRepository = companyRepository;
        _workerRepository = workerRepository;
        _workRecordRepository = workRecordRepository;
    }

    public ObservableCollection<Company> Companies { get; } = [];

    public ObservableCollection<Worker> Workers { get; } = [];

    [ObservableProperty]
    public partial Company? SelectedCompany { get; set; }

    [ObservableProperty]
    public partial Worker? SelectedWorker { get; set; }

    [ObservableProperty]
    public partial DateTime ServiceDate { get; set; } =
        DateTime.Today;

    [ObservableProperty]
    public partial string LicensePlate { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial string VehicleModel { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial string VehicleColor { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool HasBabySeat { get; set; }

    [ObservableProperty]
    public partial string Service { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool IsBusy { get; set; }

    [ObservableProperty]
    public partial string Message { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool IsMessageSuccess { get; set; }

    public bool IsNotBusy =>
        !IsBusy;

    public bool HasMessage =>
        !string.IsNullOrWhiteSpace(Message);

    public bool HasLicensePlate =>
        !string.IsNullOrWhiteSpace(LicensePlate);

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
            ClearMessage();

            string? selectedCompanyId =
                SelectedCompany?.Id;

            string? selectedWorkerId =
                SelectedWorker?.Id;

            Task<IReadOnlyList<Company>> companiesTask =
                _companyRepository.GetActiveAsync();

            Task<IReadOnlyList<Worker>> workersTask =
                _workerRepository.GetActiveAsync();

            await Task.WhenAll(
                companiesTask,
                workersTask);

            IReadOnlyList<Company> companies =
                await companiesTask;

            IReadOnlyList<Worker> workers =
                await workersTask;

            Companies.Clear();

            foreach (Company company in companies)
            {
                Companies.Add(company);
            }

            Workers.Clear();

            foreach (Worker worker in workers)
            {
                Workers.Add(worker);
            }

            SelectedCompany =
                Companies.FirstOrDefault(
                    company =>
                        company.Id == selectedCompanyId)
                ?? Companies.FirstOrDefault();

            SelectedWorker =
                Workers.FirstOrDefault(
                    worker =>
                        worker.Id == selectedWorkerId);

            if (Companies.Count == 0)
            {
                ShowError(
                    "No existen empresas activas disponibles.");

                return;
            }

            if (Workers.Count == 0)
            {
                ShowError(
                    "No existen trabajadores activos. " +
                    "La administradora debe registrar o reactivar uno.");
            }
        }
        catch (Exception ex)
        {
            ShowError(
                "No se pudieron cargar los datos del formulario: " +
                ex.Message);
        }
        finally
        {
            IsBusy = false;
        }
    }

    public async Task SaveAsync()
    {
        if (IsBusy)
        {
            return;
        }

        Company? selectedCompany =
            SelectedCompany;

        if (selectedCompany is null)
        {
            ShowError(
                "Debes seleccionar una empresa.");

            return;
        }

        Worker? selectedWorker =
            SelectedWorker;

        if (selectedWorker is null)
        {
            ShowError(
                "Debes seleccionar al trabajador que realizará el servicio.");

            return;
        }

        string normalizedPlate =
            LicensePlate
                .Trim()
                .ToUpperInvariant();

        if (string.IsNullOrWhiteSpace(normalizedPlate))
        {
            ShowError(
                "Ingresa la matrícula del vehículo.");

            return;
        }

        if (string.IsNullOrWhiteSpace(VehicleModel))
        {
            ShowError(
                "Ingresa el modelo del vehículo.");

            return;
        }

        if (string.IsNullOrWhiteSpace(VehicleColor))
        {
            ShowError(
                "Ingresa el color del vehículo.");

            return;
        }

        if (string.IsNullOrWhiteSpace(Service))
        {
            ShowError(
                "Indica el servicio solicitado o que se realizará.");

            return;
        }

        try
        {
            IsBusy = true;
            ClearMessage();

            Task<Company?> companyTask =
                _companyRepository.GetByIdAsync(
                    selectedCompany.Id);

            Task<Worker?> workerTask =
                _workerRepository.GetByIdAsync(
                    selectedWorker.Id);

            await Task.WhenAll(
                companyTask,
                workerTask);

            Company? currentCompany =
                await companyTask;

            Worker? currentWorker =
                await workerTask;

            if (currentCompany is null
                || !currentCompany.IsActive)
            {
                SelectedCompany = null;

                ShowError(
                    "La empresa seleccionada ya no está activa. " +
                    "Selecciona otra empresa.");

                return;
            }

            if (currentWorker is null
                || !currentWorker.IsActive)
            {
                SelectedWorker = null;

                ShowError(
                    "El trabajador seleccionado fue dado de baja. " +
                    "Selecciona otro trabajador activo.");

                return;
            }

            var workRecord = new WorkRecord
            {
                CompanyId =
                    currentCompany.Id,

                CompanyNameSnapshot =
                    currentCompany.Name,

                WorkerId =
                    currentWorker.Id,

                WorkerNameSnapshot =
                    currentWorker.FullName,

                ServiceDate =
                    ServiceDate.Date,

                LicensePlate =
                    normalizedPlate,

                VehicleModel =
                    VehicleModel.Trim(),

                VehicleColor =
                    VehicleColor.Trim(),

                HasBabySeat =
                    HasBabySeat,

                Service =
                    Service.Trim(),

                Status =
                    WorkRecord.PendingDeliveryStatus,

                SignedByName =
                    string.Empty,

                SignerType =
                    string.Empty,

                SignatureImageBase64 =
                    string.Empty,

                SignatureContentType =
                    "image/png",

                SignedAt =
                    null,

                DeliveredAt =
                    null
            };

            await _workRecordRepository.AddAsync(
                workRecord);

            ClearForm();

            ShowSuccess(
                "Vehículo registrado correctamente. " +
                "Queda pendiente de entrega.");

            RecordSaved?.Invoke();
        }
        catch (Exception ex)
        {
            ShowError(
                ex.Message);
        }
        finally
        {
            IsBusy = false;
        }
    }

    partial void OnIsBusyChanged(
        bool value)
    {
        OnPropertyChanged(
            nameof(IsNotBusy));
    }

    partial void OnMessageChanged(
        string value)
    {
        OnPropertyChanged(
            nameof(HasMessage));
    }

    partial void OnLicensePlateChanged(
        string value)
    {
        OnPropertyChanged(
            nameof(HasLicensePlate));
    }

    private void ClearForm()
    {
        ServiceDate =
            DateTime.Today;

        LicensePlate =
            string.Empty;

        VehicleModel =
            string.Empty;

        VehicleColor =
            string.Empty;

        HasBabySeat =
            false;

        Service =
            string.Empty;

        SelectedWorker =
            null;

        // Conservamos la empresa para registrar varios vehículos.
    }

    private void ClearMessage()
    {
        IsMessageSuccess = false;
        Message = string.Empty;
    }

    private void ShowError(
        string message)
    {
        IsMessageSuccess = false;
        Message = message;
    }

    private void ShowSuccess(
        string message)
    {
        IsMessageSuccess = true;
        Message = message;
    }
}