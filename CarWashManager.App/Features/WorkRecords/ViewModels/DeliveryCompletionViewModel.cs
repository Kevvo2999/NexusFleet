using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;

namespace CarWashManager.App.Features.WorkRecords.ViewModels;

public partial class DeliveryCompletionViewModel : ObservableObject
{
    private const string CompanyEmployeeSigner =
        "Trabajador de la empresa";

    private const string OwnerSigner =
        "Propietaria del lavadero";

    private readonly IWorkRecordRepository _workRecordRepository;

    public event Action? DeliveryCompleted;

    public DeliveryCompletionViewModel(
        IWorkRecordRepository workRecordRepository)
    {
        _workRecordRepository =
            workRecordRepository;
    }

    public IReadOnlyList<string> SignerTypes { get; } =
    [
        CompanyEmployeeSigner,
        OwnerSigner
    ];

    [ObservableProperty]
    public partial WorkRecord? SelectedRecord { get; set; }

    [ObservableProperty]
    public partial string SelectedSignerType { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial string SignedByName { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool IsBusy { get; set; }

    [ObservableProperty]
    public partial string Message { get; set; } =
        string.Empty;

    /*
     * Permite desactivar el botón mientras se guarda.
     */
    public bool IsNotBusy =>
        !IsBusy;

    /*
     * El panel rojo solo será visible cuando exista
     * realmente un mensaje para mostrar.
     */
    public bool HasMessage =>
        !string.IsNullOrWhiteSpace(
            Message);

    public void Initialize(
        WorkRecord record)
    {
        ArgumentNullException.ThrowIfNull(record);

        SelectedRecord =
            record;

        SelectedSignerType =
            string.Empty;

        SignedByName =
            string.Empty;

        Message =
            string.Empty;
    }

    public async Task CompleteDeliveryAsync(
        string signatureImageBase64)
    {
        if (IsBusy)
        {
            return;
        }

        if (SelectedRecord is null
            || string.IsNullOrWhiteSpace(
                SelectedRecord.Id))
        {
            Message =
                "No se seleccionó un vehículo válido.";

            return;
        }

        if (SelectedRecord.Status !=
            WorkRecord.PendingDeliveryStatus)
        {
            Message =
                "Este vehículo ya no se encuentra pendiente de entrega.";

            return;
        }

        if (string.IsNullOrWhiteSpace(
                SelectedSignerType))
        {
            Message =
                "Selecciona quién recibe o retira el vehículo.";

            return;
        }

        if (string.IsNullOrWhiteSpace(
                SignedByName))
        {
            Message =
                "Ingresa el nombre de la persona que firma.";

            return;
        }

        if (string.IsNullOrWhiteSpace(
                signatureImageBase64))
        {
            Message =
                "La firma es obligatoria para completar la entrega.";

            return;
        }

        string signerType =
            SelectedSignerType switch
            {
                CompanyEmployeeSigner =>
                    "company_employee",

                OwnerSigner =>
                    "owner",

                _ =>
                    string.Empty
            };

        if (string.IsNullOrWhiteSpace(
                signerType))
        {
            Message =
                "El tipo de receptor seleccionado no es válido.";

            return;
        }

        try
        {
            IsBusy =
                true;

            Message =
                string.Empty;

            /*
             * Se consulta nuevamente para evitar completar
             * un registro entregado desde otra sesión.
             */
            WorkRecord? currentRecord =
                await _workRecordRepository.GetByIdAsync(
                    SelectedRecord.Id);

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
                    "El vehículo ya fue entregado desde otra sesión.";

                return;
            }

            DateTime deliveryTime =
                DateTime.UtcNow;

            currentRecord.Status =
                WorkRecord.DeliveredStatus;

            currentRecord.SignedByName =
                SignedByName.Trim();

            currentRecord.SignerType =
                signerType;

            currentRecord.SignatureImageBase64 =
                signatureImageBase64;

            currentRecord.SignatureContentType =
                "image/png";

            currentRecord.SignedAt =
                deliveryTime;

            currentRecord.DeliveredAt =
                deliveryTime;

            await _workRecordRepository.UpdateAsync(
                currentRecord);

            SelectedRecord =
                currentRecord;

            Message =
                "Entrega registrada correctamente.";

            DeliveryCompleted?.Invoke();
        }
        catch (Exception ex)
        {
            Message =
                "No se pudo completar la entrega: " +
                ex.Message;
        }
        finally
        {
            IsBusy =
                false;
        }
    }

    partial void OnSelectedSignerTypeChanged(
        string value)
    {
        ClearValidationMessage();
    }

    partial void OnSignedByNameChanged(
        string value)
    {
        ClearValidationMessage();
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
        /*
         * Notifica al XAML cada vez que Message cambia.
         * Esto muestra u oculta la barra roja.
         */
        OnPropertyChanged(
            nameof(HasMessage));
    }

    private void ClearValidationMessage()
    {
        if (!IsBusy
            && !string.IsNullOrWhiteSpace(
                Message))
        {
            Message =
                string.Empty;
        }
    }
}