using System.Diagnostics;
using System.Globalization;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Features.Authentication.Models;
using CarWashManager.App.Features.Authentication.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.Authentication.ViewModels;

public partial class AdminDashboardViewModel : ObservableObject
{
    private static readonly TimeSpan LoadingTimeout =
        TimeSpan.FromSeconds(20);

    private readonly DashboardSummaryService _summaryService;
    private readonly IUserSession _userSession;
    private readonly IOperatorSessionService _operatorSessionService;

    public AdminDashboardViewModel(
        DashboardSummaryService summaryService,
        IUserSession userSession,
        IOperatorSessionService operatorSessionService)
    {
        _summaryService = summaryService;
        _userSession = userSession;
        _operatorSessionService = operatorSessionService;

        UpdateSessionInformation();
    }

    [ObservableProperty]
    public partial string AdministratorName { get; set; } =
        "Administradora";

    [ObservableProperty]
    public partial string AdministratorSubtitle { get; set; } =
        "Administradora · Panel de control";

    [ObservableProperty]
    public partial string OperatorSessionTitle { get; set; } =
        "Cuenta operativa";

    [ObservableProperty]
    public partial string OperatorSessionText { get; set; } =
        "Sin inicios de sesión registrados";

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
    public partial string ActiveCompaniesText { get; set; } =
        "— asociadas";

    [ObservableProperty]
    public partial string ActiveWorkersText { get; set; } =
        "— operarios";

    /*
     * Controla únicamente el indicador pequeño del resumen.
     * No debe controlar directamente el RefreshView.
     */
    [ObservableProperty]
    public partial bool IsLoading { get; set; }

    /*
     * Controla exclusivamente el indicador grande que aparece
     * cuando el usuario desliza la pantalla para actualizar.
     */
    [ObservableProperty]
    public partial bool IsRefreshing { get; set; }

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

            OperatorSessionText =
                "Consultando actividad operativa...";

            UpdateSessionInformation();

            Task<DashboardSummary> summaryTask =
                _summaryService.GetAsync(
                    includeAdministrativeMetrics: true);

            Task operatorSessionTask =
                LoadOperatorSessionAsync();

            /*
             * Evita que un problema de conexión mantenga
             * el indicador de carga activo indefinidamente.
             */
            await Task.WhenAll(
                    summaryTask,
                    operatorSessionTask)
                .WaitAsync(
                    LoadingTimeout);

            DashboardSummary summary =
                await summaryTask;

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

            ActiveCompaniesText =
                FormatCount(
                    summary.ActiveCompanies,
                    "asociada",
                    "asociadas");

            ActiveWorkersText =
                FormatCount(
                    summary.ActiveWorkers,
                    "operario",
                    "operarios");
        }
        catch (TimeoutException ex)
        {
            Debug.WriteLine(
                $"La carga del panel administrativo agotó el tiempo: {ex}");

            Message =
                "La actualización está tardando demasiado. " +
                "Verifica la conexión y desliza hacia abajo para intentarlo nuevamente.";

            if (OperatorSessionText ==
                "Consultando actividad operativa...")
            {
                OperatorSessionText =
                    "No se pudo consultar la actividad operativa.";
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cargar el panel administrativo: {ex}");

            Message =
                "No se pudo actualizar el resumen. " +
                "Desliza hacia abajo para intentarlo nuevamente.";

            if (OperatorSessionText ==
                "Consultando actividad operativa...")
            {
                OperatorSessionText =
                    "No se pudo consultar la actividad operativa.";
            }
        }
        finally
        {
            IsLoading = false;
        }
    }

    [RelayCommand]
    private async Task RefreshAsync()
    {
        try
        {
            await LoadAsync();
        }
        finally
        {
            /*
             * Se garantiza que el indicador grande del RefreshView
             * siempre se detenga, incluso si ocurre un error.
             */
            IsRefreshing = false;
        }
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

        AdministratorName =
            string.IsNullOrWhiteSpace(
                fullName)
                ? "Administradora"
                : fullName;

        /*
         * No mostramos la hora del administrador.
         * La única hora compartida en este panel será
         * la correspondiente a la cuenta operativa.
         */
        AdministratorSubtitle =
            "Administradora · Panel de control";
    }

    private async Task LoadOperatorSessionAsync()
    {
        try
        {
            OperatorSessionInfo? operatorSession =
                await _operatorSessionService
                    .GetLatestAsync();

            if (operatorSession is null)
            {
                OperatorSessionText =
                    "Aún no se ha registrado un inicio de sesión.";

                return;
            }

            DateTimeOffset localStartedAt =
                operatorSession.StartedAt
                    .ToLocalTime();

            DateTime currentDate =
                DateTimeOffset.Now.Date;

            if (localStartedAt.Date == currentDate)
            {
                string timeText =
                    localStartedAt.ToString(
                        "HH:mm",
                        CultureInfo.CurrentCulture);

                OperatorSessionText =
                    $"Sesión iniciada hoy a las {timeText}";

                return;
            }

            if (localStartedAt.Date ==
                currentDate.AddDays(-1))
            {
                string timeText =
                    localStartedAt.ToString(
                        "HH:mm",
                        CultureInfo.CurrentCulture);

                OperatorSessionText =
                    $"Último inicio ayer a las {timeText}";

                return;
            }

            string dateText =
                localStartedAt.ToString(
                    "dd/MM/yyyy",
                    CultureInfo.CurrentCulture);

            string startTimeText =
                localStartedAt.ToString(
                    "HH:mm",
                    CultureInfo.CurrentCulture);

            OperatorSessionText =
                $"Último inicio {dateText} a las {startTimeText}";
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"No se pudo consultar la sesión operativa: {ex}");

            OperatorSessionText =
                "No se pudo consultar la actividad operativa.";
        }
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