using System.Collections.ObjectModel;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;

namespace CarWashManager.App.Features.WorkRecords.ViewModels;

public partial class DeliveredRecordCorrectionViewModel
    : ObservableObject
{
    private readonly ICompanyRepository _companyRepository;
    private readonly IWorkerRepository _workerRepository;
    private readonly IWorkRecordRepository _workRecordRepository;

    private string _recordId = string.Empty;

    public event Action? CorrectionSaved;

    public DeliveredRecordCorrectionViewModel(
        ICompanyRepository companyRepository,
        IWorkerRepository workerRepository,
        IWorkRecordRepository workRecordRepository)
    {
        _companyRepository = companyRepository;
        _workerRepository = workerRepository;
        _workRecordRepository = workRecordRepository;
    }

    public ObservableCollection<Company> Companies { get; } =
        new();

    public ObservableCollection<Worker> Workers { get; } =
        new();

    [ObservableProperty]
    private Company? selectedCompany;

    [ObservableProperty]
    private Worker? selectedWorker;

    [ObservableProperty]
    private DateTime serviceDate =
        DateTime.Today;

    [ObservableProperty]
    private string licensePlate =
        string.Empty;

    [ObservableProperty]
    private string vehicleModel =
        string.Empty;

    [ObservableProperty]
    private string vehicleColor =
        string.Empty;

    [ObservableProperty]
    private bool hasBabySeat;

    [ObservableProperty]
    private string service =
        string.Empty;

    [ObservableProperty]
    private string signedByName =
        string.Empty;

    [ObservableProperty]
    private DateTime? deliveredAt;

    [ObservableProperty]
    private string correctionReason =
        string.Empty;

    [ObservableProperty]
    private bool isBusy;

    [ObservableProperty]
    private string message =
        string.Empty;

    public async Task InitializeAsync(
        WorkRecord record)
    {
        ArgumentNullException.ThrowIfNull(record);

        if (IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            Message = string.Empty;
            _recordId = string.Empty;

            if (string.IsNullOrWhiteSpace(record.Id))
            {
                throw new InvalidOperationException(
                    "El registro seleccionado no tiene un identificador válido.");
            }

            WorkRecord? currentRecord =
                await _workRecordRepository.GetByIdAsync(
                    record.Id);

            if (currentRecord is null)
            {
                throw new InvalidOperationException(
                    "El registro ya no existe.");
            }

            if (currentRecord.Status !=
                WorkRecord.DeliveredStatus)
            {
                throw new InvalidOperationException(
                    "Solo pueden corregirse registros entregados desde esta pantalla.");
            }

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

            _recordId =
                currentRecord.Id;

            SelectedCompany =
                Companies.FirstOrDefault(
                    company =>
                        company.Id ==
                        currentRecord.CompanyId);

            SelectedWorker =
                Workers.FirstOrDefault(
                    worker =>
                        worker.Id ==
                        currentRecord.WorkerId);

            ServiceDate =
                currentRecord.ServiceDate.Date;

            LicensePlate =
                currentRecord.LicensePlate;

            VehicleModel =
                currentRecord.VehicleModel;

            VehicleColor =
                currentRecord.VehicleColor;

            HasBabySeat =
                currentRecord.HasBabySeat;

            Service =
                currentRecord.Service;

            SignedByName =
                currentRecord.SignedByName;

            DeliveredAt =
                currentRecord.DeliveredAt;

            CorrectionReason =
                string.Empty;

            if (SelectedCompany is null)
            {
                Message =
                    "La empresa asociada ya no está activa. " +
                    "Debes seleccionar una empresa activa.";
            }
            else if (SelectedWorker is null)
            {
                Message =
                    "El trabajador asociado ya no está activo. " +
                    "Debes seleccionar un trabajador activo.";
            }
        }
        catch (Exception ex)
        {
            _recordId =
                string.Empty;

            HasBabySeat =
                false;

            Message =
                "No se pudieron cargar los datos del registro: " +
                ex.Message;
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

        if (string.IsNullOrWhiteSpace(_recordId))
        {
            Message =
                "No se seleccionó un registro válido.";

            return;
        }

        Company? selectedCompanyValue =
            SelectedCompany;

        if (selectedCompanyValue is null)
        {
            Message =
                "Debes seleccionar una empresa activa.";

            return;
        }

        Worker? selectedWorkerValue =
            SelectedWorker;

        if (selectedWorkerValue is null)
        {
            Message =
                "Debes seleccionar un trabajador activo.";

            return;
        }

        string normalizedPlate =
            (LicensePlate ?? string.Empty)
            .Trim()
            .ToUpperInvariant();

        string normalizedModel =
            (VehicleModel ?? string.Empty)
            .Trim();

        string normalizedColor =
            (VehicleColor ?? string.Empty)
            .Trim();

        string normalizedService =
            (Service ?? string.Empty)
            .Trim();

        string normalizedReason =
            (CorrectionReason ?? string.Empty)
            .Trim();

        if (string.IsNullOrWhiteSpace(normalizedPlate))
        {
            Message =
                "La patente del vehículo es obligatoria.";

            return;
        }

        if (normalizedPlate.Length > 20)
        {
            Message =
                "La patente no puede superar los 20 caracteres.";

            return;
        }

        if (string.IsNullOrWhiteSpace(normalizedModel))
        {
            Message =
                "El modelo del vehículo es obligatorio.";

            return;
        }

        if (normalizedModel.Length > 100)
        {
            Message =
                "El modelo no puede superar los 100 caracteres.";

            return;
        }

        if (string.IsNullOrWhiteSpace(normalizedColor))
        {
            Message =
                "El color del vehículo es obligatorio.";

            return;
        }

        if (normalizedColor.Length > 50)
        {
            Message =
                "El color no puede superar los 50 caracteres.";

            return;
        }

        if (string.IsNullOrWhiteSpace(normalizedService))
        {
            Message =
                "Debes indicar el servicio realizado.";

            return;
        }

        if (normalizedService.Length > 500)
        {
            Message =
                "La descripción del servicio no puede superar los 500 caracteres.";

            return;
        }

        if (string.IsNullOrWhiteSpace(normalizedReason))
        {
            Message =
                "Debes indicar el motivo de la corrección.";

            return;
        }

        if (normalizedReason.Length < 5)
        {
            Message =
                "El motivo debe contener al menos 5 caracteres.";

            return;
        }

        if (normalizedReason.Length > 500)
        {
            Message =
                "El motivo no puede superar los 500 caracteres.";

            return;
        }

        try
        {
            IsBusy = true;
            Message = string.Empty;

            Task<IReadOnlyList<Company>> companiesTask =
                _companyRepository.GetActiveAsync();

            Task<IReadOnlyList<Worker>> workersTask =
                _workerRepository.GetActiveAsync();

            await Task.WhenAll(
                companiesTask,
                workersTask);

            Company? currentCompany =
                (await companiesTask)
                .FirstOrDefault(
                    company =>
                        company.Id ==
                        selectedCompanyValue.Id);

            Worker? currentWorker =
                (await workersTask)
                .FirstOrDefault(
                    worker =>
                        worker.Id ==
                        selectedWorkerValue.Id);

            if (currentCompany is null)
            {
                SelectedCompany = null;

                Message =
                    "La empresa seleccionada ya no está activa.";

                return;
            }

            if (currentWorker is null)
            {
                SelectedWorker = null;

                Message =
                    "El trabajador seleccionado ya no está activo.";

                return;
            }

            WorkRecord? currentRecord =
                await _workRecordRepository.GetByIdAsync(
                    _recordId);

            if (currentRecord is null)
            {
                Message =
                    "El registro ya no existe.";

                return;
            }

            if (currentRecord.Status !=
                WorkRecord.DeliveredStatus)
            {
                Message =
                    "El registro ya no se encuentra entregado.";

                return;
            }

            /*
             * Datos operativos que la administradora
             * puede corregir.
             */
            currentRecord.CompanyId =
                currentCompany.Id;

            currentRecord.CompanyNameSnapshot =
                currentCompany.Name;

            currentRecord.WorkerId =
                currentWorker.Id;

            currentRecord.WorkerNameSnapshot =
                currentWorker.FullName;

            currentRecord.ServiceDate =
                ServiceDate.Date;

            currentRecord.LicensePlate =
                normalizedPlate;

            currentRecord.VehicleModel =
                normalizedModel;

            currentRecord.VehicleColor =
                normalizedColor;

            currentRecord.HasBabySeat =
                HasBabySeat;

            currentRecord.Service =
                normalizedService;

            currentRecord.CorrectionReason =
                normalizedReason;

            /*
             * No modificamos la firma, el receptor,
             * las fechas de entrega, el estado ni los
             * datos originales de creación.
             */
            await _workRecordRepository.UpdateAsync(
                currentRecord);

            Message =
                "Registro corregido correctamente.";

            CorrectionSaved?.Invoke();
        }
        catch (Exception ex)
        {
            Message =
                "No se pudo guardar la corrección: " +
                ex.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }
}