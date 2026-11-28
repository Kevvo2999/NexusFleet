using System.Diagnostics;
using System.Globalization;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Features.Authentication.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.Authentication.ViewModels;

public partial class OperatorDashboardViewModel : ObservableObject
{
    private readonly DashboardSummaryService _summaryService;
    private readonly IUserSession _userSession;

    public OperatorDashboardViewModel(
        DashboardSummaryService summaryService,
        IUserSession userSession)
    {
        _summaryService = summaryService;
        _userSession = userSession;

        UpdateSessionInformation();
    }

    [ObservableProperty]
    public partial string OperatorName { get; set; } =
        "Operador";

    [ObservableProperty]
    public partial string OperatorSubtitle { get; set; } =
        "Operador · Sesión activa";

    [ObservableProperty]
    public partial string RegisteredTodayText { get; set; } =
        "—";

    [ObservableProperty]
    public partial string DeliveredTodayText { get; set; } =
        "—";

    [ObservableProperty]
    public partial string PendingText { get; set; } =
        "—";

    [ObservableProperty]
    public partial string PendingBadgeText { get; set; } =
        "CARGANDO";

    [ObservableProperty]
    public partial bool IsLoading { get; set; }

    [ObservableProperty]
    public partial string Message { get; set; } =
        string.Empty;

    public bool HasMessage =>
        !string.IsNullOrWhiteSpace(
            Message);

    public async Task LoadAsync()
    {
        if (IsLoading)
        {
            return;
        }

        try
        {
            IsLoading = true;
            Message = string.Empty;

            UpdateSessionInformation();

            DashboardSummary summary =
                await _summaryService.GetAsync(
                    includeAdministrativeMetrics: false);

            RegisteredTodayText =
                summary.RegisteredToday.ToString(
                    CultureInfo.CurrentCulture);

            DeliveredTodayText =
                summary.DeliveredToday.ToString(
                    CultureInfo.CurrentCulture);

            PendingText =
                summary.Pending.ToString(
                    CultureInfo.CurrentCulture);

            PendingBadgeText =
                FormatCount(
                        summary.Pending,
                        "pendiente",
                        "pendientes")
                    .ToUpper(
                        CultureInfo.CurrentCulture);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cargar el panel del operador: {ex}");

            Message =
                "No se pudo actualizar el resumen. " +
                "Desliza hacia abajo para intentarlo nuevamente.";
        }
        finally
        {
            IsLoading = false;
        }
    }

    [RelayCommand]
    private async Task RefreshAsync()
    {
        await LoadAsync();
    }

    partial void OnMessageChanged(
        string value)
    {
        OnPropertyChanged(
            nameof(HasMessage));
    }

    private void UpdateSessionInformation()
    {
        string fullName =
            _userSession.Profile?.FullName?.Trim()
            ?? string.Empty;

        OperatorName =
            string.IsNullOrWhiteSpace(
                fullName)
                ? "Operador"
                : fullName;

        if (_userSession.SessionStartedAt
            is DateTimeOffset sessionStartedAt)
        {
            string localStartTime =
                sessionStartedAt
                    .ToLocalTime()
                    .ToString(
                        "HH:mm",
                        CultureInfo.CurrentCulture);

            OperatorSubtitle =
                $"Operador · Sesión iniciada {localStartTime}";

            return;
        }

        OperatorSubtitle =
            "Operador · Sesión activa";
    }

    private static string FormatCount(
        int count,
        string singular,
        string plural)
    {
        string noun =
            count == 1
                ? singular
                : plural;

        return
            $"{count.ToString(CultureInfo.CurrentCulture)} {noun}";
    }
}