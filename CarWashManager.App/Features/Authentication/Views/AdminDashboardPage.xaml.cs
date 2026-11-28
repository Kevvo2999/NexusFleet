using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Features.Authentication.ViewModels;
using CarWashManager.App.Features.Companies.Views;
using CarWashManager.App.Features.Workers.Views;
using CarWashManager.App.Features.WorkRecords.Views;

namespace CarWashManager.App.Features.Authentication.Views;

public partial class AdminDashboardPage : ContentPage
{
    private readonly AdminDashboardViewModel _viewModel;
    private readonly CompaniesPage _companiesPage;
    private readonly WorkersPage _workersPage;
    private readonly WorkRecordFormPage _workRecordFormPage;
    private readonly PendingDeliveriesPage _pendingDeliveriesPage;
    private readonly WorkRecordsListPage _workRecordsListPage;
    private readonly IUserSession _userSession;
    private readonly ISecureSessionStorage _secureSessionStorage;

    private bool _isLoggingOut;
    private bool _isNavigating;
    private bool _isAnimatingEntrance;

    private double _lastPageWidth = -1;

    public AdminDashboardPage(
        AdminDashboardViewModel viewModel,
        CompaniesPage companiesPage,
        WorkersPage workersPage,
        WorkRecordFormPage workRecordFormPage,
        PendingDeliveriesPage pendingDeliveriesPage,
        WorkRecordsListPage workRecordsListPage,
        IUserSession userSession,
        ISecureSessionStorage secureSessionStorage)
    {
        InitializeComponent();

        _viewModel = viewModel;
        _companiesPage = companiesPage;
        _workersPage = workersPage;
        _workRecordFormPage = workRecordFormPage;
        _pendingDeliveriesPage = pendingDeliveriesPage;
        _workRecordsListPage = workRecordsListPage;
        _userSession = userSession;
        _secureSessionStorage = secureSessionStorage;

        BindingContext =
            _viewModel;

        DashboardContent.MaximumWidthRequest =
            430;

        BottomNavigation.MaximumWidthRequest =
            430;

        UiInteractionFeedback.EnableForPage(
            this);

        NavigationPage.SetHasBackButton(
            this,
            false);
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();

        UiInteractionFeedback.EnableForPage(
            this);

        Task entranceAnimation =
            AnimatePageEntranceAsync();

        await _viewModel.LoadAsync();

        UiInteractionFeedback.EnableForPage(
            this);

        await entranceAnimation;
    }

    /*
     * El panel es la raíz de la sesión autenticada.
     * El botón físico Atrás no debe regresar al LoginPage.
     *
     * Las pantallas abiertas desde el panel conservan
     * su comportamiento normal de navegación.
     */
    protected override bool OnBackButtonPressed()
    {
        return true;
    }

    protected override void OnSizeAllocated(
        double width,
        double height)
    {
        base.OnSizeAllocated(
            width,
            height);

        if (width <= 0
            || double.IsNaN(width)
            || double.IsInfinity(width)
            || Math.Abs(
                width - _lastPageWidth) < 0.5)
        {
            return;
        }

        _lastPageWidth =
            width;

        double contentWidth =
            Math.Min(
                width,
                430);

        DashboardContent.WidthRequest =
            contentWidth;

        BottomNavigation.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 350
                ? 12
                : 16;

        DashboardContent.Padding =
            new Thickness(
                horizontalPadding,
                18,
                horizontalPadding,
                28);
    }

    private async Task AnimatePageEntranceAsync()
    {
        if (_isAnimatingEntrance)
        {
            return;
        }

        try
        {
            _isAnimatingEntrance =
                true;

            DashboardContent.Opacity =
                0.45;

            DashboardContent.TranslationY =
                10;

            BottomNavigation.Opacity =
                0.65;

            await Task.WhenAll(
                DashboardContent.FadeToAsync(
                    1,
                    210,
                    Easing.CubicOut),

                DashboardContent.TranslateToAsync(
                    0,
                    0,
                    210,
                    Easing.CubicOut),

                BottomNavigation.FadeToAsync(
                    1,
                    170,
                    Easing.CubicOut));
        }
        finally
        {
            DashboardContent.Opacity =
                1;

            DashboardContent.TranslationY =
                0;

            BottomNavigation.Opacity =
                1;

            _isAnimatingEntrance =
                false;
        }
    }

    private async void OnRegisterWorkClicked(
        object? sender,
        EventArgs e)
    {
        if (_isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateSafelyAsync(
            _workRecordFormPage);
    }

    private async void OnPendingDeliveriesClicked(
        object? sender,
        EventArgs e)
    {
        if (_isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateSafelyAsync(
            _pendingDeliveriesPage);
    }

    private async void OnWorkHistoryClicked(
        object? sender,
        EventArgs e)
    {
        if (_isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateSafelyAsync(
            _workRecordsListPage);
    }

    private async void OnCompaniesClicked(
        object? sender,
        EventArgs e)
    {
        if (_isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateSafelyAsync(
            _companiesPage);
    }

    private async void OnWorkersClicked(
        object? sender,
        EventArgs e)
    {
        if (_isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateSafelyAsync(
            _workersPage);
    }

    private async Task NavigateSafelyAsync(
        Page page)
    {
        if (_isNavigating)
        {
            return;
        }

        try
        {
            _isNavigating =
                true;

            await Navigation.PushAsync(
                page);
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine(
                $"Error de navegación: {ex}");

            await DisplayAlertAsync(
                "No se pudo abrir la pantalla",
                ex.Message,
                "Aceptar");
        }
        finally
        {
            _isNavigating =
                false;
        }
    }

    private async void OnLogoutClicked(
        object? sender,
        EventArgs e)
    {
        if (_isLoggingOut)
        {
            return;
        }

        try
        {
            _isLoggingOut =
                true;

            await UiInteractionFeedback.PlayAsync(
                sender,
                0.97,
                0.80);

            _secureSessionStorage.Clear();
            _userSession.Clear();

            await Navigation.PopToRootAsync(
                false);
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine(
                $"Error al cerrar sesión: {ex}");

            await DisplayAlertAsync(
                "No se pudo cerrar sesión",
                ex.Message,
                "Aceptar");
        }
        finally
        {
            _isLoggingOut =
                false;
        }
    }
}