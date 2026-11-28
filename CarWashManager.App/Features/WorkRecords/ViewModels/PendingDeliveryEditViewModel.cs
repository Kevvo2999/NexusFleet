using System.Collections.ObjectModel;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;

namespace CarWashManager.App.Features.WorkRecords.ViewModels;

public partial class PendingDeliveryEditViewModel : ObservableObject
{
    private readonly ICompanyRepository _companyRepository;
    private readonly IWorkerRepository _workerRepository;
    private readonly IWorkRecordRepository _workRecordRepository;

    private string _recordId = string.Empty;

    public event Action? RecordUpdated;

    public PendingDeliveryEditViewModel(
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
                WorkRecord.PendingDeliveryStatus)
            {
                throw new InvalidOperationException(
                    "Este vehículo ya fue entregado y no puede editarse desde esta pantalla.");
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
                        company.Id == currentRecord.CompanyId);

            SelectedWorker =
                Workers.FirstOrDefault(
                    worker =>
                        worker.Id == currentRecord.WorkerId);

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

            if (SelectedCompany is null)
            {
                Message =
                    "La empresa asociada ya no está activa. " +
                    "Debes seleccionar una empresa activa antes de guardar.";
            }
            else if (SelectedWorker is null)
            {
                Message =
                    "El trabajador asociado ya no está activo. " +
                    "Debes seleccionar un trabajador activo antes de guardar.";
            }
        }
        catch (Exception ex)
        {
            _recordId =
                string.Empty;

            HasBabySeat =
                false;

            Message =
                "No se pudieron cargar los datos del vehículo: " +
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

        if (SelectedCompany is null)
        {
            Message =
                "Debes seleccionar una empresa activa.";

            return;
        }

        if (SelectedWorker is null)
        {
            Message =
                "Debes seleccionar un trabajador activo.";

            return;
        }

        string normalizedPlate =
            LicensePlate
                .Trim()
                .ToUpperInvariant();

        if (string.IsNullOrWhiteSpace(normalizedPlate))
        {
            Message =
                "La patente del vehículo es obligatoria.";

            return;
        }

        if (string.IsNullOrWhiteSpace(VehicleModel))
        {
            Message =
                "El modelo del vehículo es obligatorio.";

            return;
        }

        if (string.IsNullOrWhiteSpace(VehicleColor))
        {
            Message =
                "El color del vehículo es obligatorio.";

            return;
        }

        if (string.IsNullOrWhiteSpace(Service))
        {
            Message =
                "Debes indicar el servicio solicitado.";

            return;
        }

        try
        {
            IsBusy = true;
            Message = string.Empty;

            /*
             * Verificamos nuevamente que la empresa y el trabajador
             * continúen activos justo antes de guardar.
             */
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
                        company.Id == SelectedCompany.Id);

            Worker? currentWorker =
                (await workersTask)
                .FirstOrDefault(
                    worker =>
                        worker.Id == SelectedWorker.Id);

            if (currentCompany is null)
            {
                SelectedCompany = null;

                Message =
                    "La empresa seleccionada fue dada de baja. " +
                    "Selecciona otra empresa activa.";

                return;
            }

            if (currentWorker is null)
            {
                SelectedWorker = null;

                Message =
                    "El trabajador seleccionado fue dado de baja. " +
                    "Selecciona otro trabajador activo.";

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
                WorkRecord.PendingDeliveryStatus)
            {
                Message =
                    "El vehículo ya fue entregado desde otra sesión " +
                    "y sus datos ya no pueden modificarse.";

                return;
            }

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
                VehicleModel.Trim();

            currentRecord.VehicleColor =
                VehicleColor.Trim();

            currentRecord.HasBabySeat =
                HasBabySeat;

            currentRecord.Service =
                Service.Trim();

            /*
             * La edición no puede cambiar el estado ni agregar
             * datos de entrega o firma.
             */
            currentRecord.Status =
                WorkRecord.PendingDeliveryStatus;

            currentRecord.SignedByName =
                string.Empty;

            currentRecord.SignerType =
                string.Empty;

            currentRecord.SignatureImageBase64 =
                string.Empty;

            currentRecord.SignatureContentType =
                "image/png";

            currentRecord.SignedAt =
                null;

            currentRecord.DeliveredAt =
                null;

            await _workRecordRepository.UpdateAsync(
                currentRecord);

            Message =
                "Datos del vehículo actualizados correctamente.";

            RecordUpdated?.Invoke();
        }
        catch (Exception ex)
        {
            Message =
                "No se pudieron actualizar los datos: " +
                ex.Message;
        }
        finally
        {
            IsBusy = false;
        }
    }
}