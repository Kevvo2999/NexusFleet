using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Features.Authentication.ViewModels;
using CarWashManager.App.Features.WorkRecords.Views;

namespace CarWashManager.App.Features.Authentication.Views;

public partial class OperatorDashboardPage : ContentPage
{
    private readonly OperatorDashboardViewModel _viewModel;
    private readonly WorkRecordFormPage _workRecordFormPage;
    private readonly PendingDeliveriesPage _pendingDeliveriesPage;
    private readonly WorkRecordsListPage _workRecordsListPage;
    private readonly IUserSession _userSession;
    private readonly ISecureSessionStorage _secureSessionStorage;

    private bool _isLoggingOut;
    private bool _isNavigating;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public OperatorDashboardPage(
        OperatorDashboardViewModel viewModel,
        WorkRecordFormPage workRecordFormPage,
        PendingDeliveriesPage pendingDeliveriesPage,
        WorkRecordsListPage workRecordsListPage,
        IUserSession userSession,
        ISecureSessionStorage secureSessionStorage)
    {
        InitializeComponent();

        _viewModel = viewModel;
        _workRecordFormPage = workRecordFormPage;
        _pendingDeliveriesPage = pendingDeliveriesPage;
        _workRecordsListPage = workRecordsListPage;
        _userSession = userSession;
        _secureSessionStorage = secureSessionStorage;

        BindingContext =
            _viewModel;

        NavigationPage.SetHasBackButton(
            this,
            false);

        PrepareEntranceAnimation();

        UiInteractionFeedback.EnableForPage(
            this);
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();

        UiInteractionFeedback.EnableForPage(
            this);

        Task entranceAnimationTask =
            PlayEntranceAnimationAsync();

        await _viewModel.LoadAsync();

        /*
         * Se ejecuta nuevamente por si la carga creó
         * elementos visuales dinámicos.
         */
        UiInteractionFeedback.EnableForPage(
            this);

        await entranceAnimationTask;
    }

    /*
     * El panel del operador representa la raíz de su sesión.
     * El botón físico Atrás no debe regresar al LoginPage.
     *
     * Las flechas y el botón físico Atrás seguirán funcionando
     * normalmente en las páginas abiertas desde este panel.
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
            contentWidth < 340
                ? 12
                : 16;

        DashboardContent.Padding =
            new Thickness(
                horizontalPadding,
                18,
                horizontalPadding,
                28);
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
                pressedScale: 0.97,
                pressedOpacity: 0.80);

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

    private void PrepareEntranceAnimation()
    {
        DashboardContent.Opacity =
            0;

        DashboardContent.TranslationY =
            14;

        BottomNavigation.Opacity =
            0;

        BottomNavigation.TranslationY =
            10;
    }

    private async Task PlayEntranceAnimationAsync()
    {
        if (_hasPlayedEntranceAnimation)
        {
            return;
        }

        _hasPlayedEntranceAnimation =
            true;

        try
        {
            await Task.WhenAll(
                DashboardContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),

                DashboardContent.TranslateToAsync(
                    0,
                    0,
                    320,
                    Easing.CubicOut),

                BottomNavigation.FadeToAsync(
                    1,
                    320,
                    Easing.CubicOut),

                BottomNavigation.TranslateToAsync(
                    0,
                    0,
                    320,
                    Easing.CubicOut));
        }
        catch
        {
            DashboardContent.Opacity =
                1;

            DashboardContent.TranslationY =
                0;

            BottomNavigation.Opacity =
                1;

            BottomNavigation.TranslationY =
                0;
        }
    }
}