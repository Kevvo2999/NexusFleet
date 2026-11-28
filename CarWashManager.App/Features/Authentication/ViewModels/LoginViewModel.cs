using System.Diagnostics;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Features.Authentication.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.Authentication.ViewModels;

public partial class LoginViewModel : ObservableObject
{
    private const string AdminRole =
        "admin";

    private const string OperatorRole =
        "operator";

    private readonly IAuthenticationService
        _authenticationService;

    private readonly IUserProfileService
        _userProfileService;

    private readonly IUserSession
        _userSession;

    private readonly ISecureSessionStorage
        _secureSessionStorage;

    private readonly IOperatorSessionService
        _operatorSessionService;

    private bool _hasTriedSessionRestore;

    public event Action? AdminLoginSucceeded;

    public event Action? OperatorLoginSucceeded;

    public LoginViewModel(
        IAuthenticationService authenticationService,
        IUserProfileService userProfileService,
        IUserSession userSession,
        ISecureSessionStorage secureSessionStorage,
        IOperatorSessionService operatorSessionService)
    {
        _authenticationService =
            authenticationService;

        _userProfileService =
            userProfileService;

        _userSession =
            userSession;

        _secureSessionStorage =
            secureSessionStorage;

        _operatorSessionService =
            operatorSessionService;
    }

    [ObservableProperty]
    public partial string Email { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial string Password { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool IsBusy { get; set; }

    [ObservableProperty]
    public partial string Message { get; set; } =
        string.Empty;

    public async Task TryRestoreSessionAsync()
    {
        if (_hasTriedSessionRestore
            || IsBusy)
        {
            return;
        }

        _hasTriedSessionRestore =
            true;

        try
        {
            IsBusy =
                true;

            Message =
                string.Empty;

            string? refreshToken =
                await _secureSessionStorage
                    .GetRefreshTokenAsync();

            if (string.IsNullOrWhiteSpace(
                    refreshToken))
            {
                return;
            }

            var refreshedAuthentication =
                await _authenticationService
                    .RefreshTokenAsync(
                        refreshToken);

            var profile =
                await _userProfileService.GetByIdAsync(
                    refreshedAuthentication.UserId,
                    refreshedAuthentication.IdToken);

            if (!profile.IsActive)
            {
                ClearSession();

                Message =
                    "La cuenta guardada se encuentra desactivada.";

                return;
            }

            if (!IsSupportedRole(
                    profile.Role))
            {
                ClearSession();

                Message =
                    "El rol de esta cuenta no tiene una pantalla asignada.";

                return;
            }

            _userSession.Start(
                refreshedAuthentication.UserId,
                refreshedAuthentication.IdToken,
                profile);

            await _secureSessionStorage
                .SaveRefreshTokenAsync(
                    refreshedAuthentication.RefreshToken);

            /*
             * La restauración representa el comienzo de una
             * nueva sesión de uso de la aplicación.
             */
            await TryRecordOperatorSessionAsync(
                profile.Role);

            OpenDashboardForRole(
                profile.Role);
        }
        catch
        {
            ClearSession();

            Message =
                "La sesión guardada expiró. Inicia sesión nuevamente.";
        }
        finally
        {
            IsBusy =
                false;
        }
    }

    [RelayCommand]
    private async Task LoginAsync()
    {
        if (IsBusy)
        {
            return;
        }

        try
        {
            IsBusy =
                true;

            Message =
                string.Empty;

            var authentication =
                await _authenticationService.SignInAsync(
                    Email,
                    Password);

            var profile =
                await _userProfileService.GetByIdAsync(
                    authentication.LocalId,
                    authentication.IdToken);

            if (!profile.IsActive)
            {
                ClearSession();

                Message =
                    "Este usuario se encuentra desactivado.";

                return;
            }

            if (!IsSupportedRole(
                    profile.Role))
            {
                ClearSession();

                Message =
                    "El rol de este usuario no tiene una pantalla asignada.";

                return;
            }

            _userSession.Start(
                authentication.LocalId,
                authentication.IdToken,
                profile);

            await _secureSessionStorage
                .SaveRefreshTokenAsync(
                    authentication.RefreshToken);

            /*
             * Solo la cuenta operativa compartida escribe
             * su hora de acceso en Firestore.
             */
            await TryRecordOperatorSessionAsync(
                profile.Role);

            Password =
                string.Empty;

            OpenDashboardForRole(
                profile.Role);
        }
        catch (Exception ex)
        {
            _userSession.Clear();

            Message =
                ex.Message;
        }
        finally
        {
            IsBusy =
                false;
        }
    }

    private async Task TryRecordOperatorSessionAsync(
        string role)
    {
        if (!role.Equals(
                OperatorRole,
                StringComparison.OrdinalIgnoreCase))
        {
            return;
        }

        try
        {
            await _operatorSessionService
                .RecordCurrentSessionAsync();
        }
        catch (Exception ex)
        {
            /*
             * Registrar actividad es una función secundaria.
             * Un problema de red no debe impedir que el
             * operador utilice la aplicación.
             */
            Debug.WriteLine(
                "No se pudo sincronizar el inicio " +
                $"de la sesión operativa: {ex}");
        }
    }

    private static bool IsSupportedRole(
        string role)
    {
        return role.Equals(
                   AdminRole,
                   StringComparison.OrdinalIgnoreCase)
               || role.Equals(
                   OperatorRole,
                   StringComparison.OrdinalIgnoreCase);
    }

    private void OpenDashboardForRole(
        string role)
    {
        if (role.Equals(
                AdminRole,
                StringComparison.OrdinalIgnoreCase))
        {
            AdminLoginSucceeded?.Invoke();
            return;
        }

        if (role.Equals(
                OperatorRole,
                StringComparison.OrdinalIgnoreCase))
        {
            OperatorLoginSucceeded?.Invoke();
        }
    }

    private void ClearSession()
    {
        _userSession.Clear();
        _secureSessionStorage.Clear();
    }
}