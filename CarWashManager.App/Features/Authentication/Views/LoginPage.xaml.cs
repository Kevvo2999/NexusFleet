using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Features.Authentication.ViewModels;

namespace CarWashManager.App.Features.Authentication.Views;

public partial class LoginPage : ContentPage
{
    private readonly LoginViewModel _viewModel;
    private readonly AdminDashboardPage _adminDashboardPage;
    private readonly OperatorDashboardPage _operatorDashboardPage;

    private ContentPage? _pendingDashboardPage;

    private bool _isOpeningDashboard;
    private bool _isPasswordVisible;
    private bool _isTogglingPassword;
    private bool _hasShownStartup;
    private bool _isRunningStartup;
    private bool _isAnimatingLoginContent;
    private bool _hasAnimatedLoginContent;

    private double _lastPageWidth = -1;
    private double _lastPageHeight = -1;

    public LoginPage(
        LoginViewModel viewModel,
        AdminDashboardPage adminDashboardPage,
        OperatorDashboardPage operatorDashboardPage)
    {
        InitializeComponent();

        _viewModel = viewModel;
        _adminDashboardPage = adminDashboardPage;
        _operatorDashboardPage = operatorDashboardPage;

        BindingContext = _viewModel;

        _viewModel.AdminLoginSucceeded +=
            OnAdminLoginSucceeded;

        _viewModel.OperatorLoginSucceeded +=
            OnOperatorLoginSucceeded;

        PrepareLoginEntrance();

        UiInteractionFeedback.EnableForPage(
            this);
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();

        UiInteractionFeedback.EnableForPage(
            this);

        if (_hasShownStartup)
        {
            ResetPasswordVisibility();

            _hasAnimatedLoginContent = false;

            PrepareLoginEntrance();

            await _viewModel.TryRestoreSessionAsync();

            // Permite procesar cualquier navegación solicitada
            // durante la restauración de la sesión.
            await Task.Yield();

            Page? currentPage =
                Navigation.NavigationStack
                    .LastOrDefault();

            if (currentPage == this
                && !_isOpeningDashboard
                && _pendingDashboardPage is null)
            {
                await ShowLoginContentAsync();
            }

            return;
        }

        _hasShownStartup = true;

        await RunStartupAsync();
    }

    protected override void OnSizeAllocated(
        double width,
        double height)
    {
        base.OnSizeAllocated(
            width,
            height);

        if (width <= 0
            || height <= 0
            || double.IsNaN(width)
            || double.IsNaN(height)
            || double.IsInfinity(width)
            || double.IsInfinity(height))
        {
            return;
        }

        if (Math.Abs(width - _lastPageWidth) < 0.5
            && Math.Abs(height - _lastPageHeight) < 0.5)
        {
            return;
        }

        _lastPageWidth = width;
        _lastPageHeight = height;

        double contentWidth =
            Math.Min(
                width,
                390);

        LoginContent.WidthRequest =
            contentWidth;

        StartupContent.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 20
                : 24;

        LoginContent.Padding =
            new Thickness(
                horizontalPadding,
                0);

        bool hasCompactHeight =
            height < 620;

        StartupContent.Padding =
            hasCompactHeight
                ? new Thickness(
                    24,
                    20,
                    24,
                    24)
                : new Thickness(
                    24,
                    32,
                    24,
                    40);

        StartupBrand.TranslationY =
            hasCompactHeight
                ? -6
                : -24;

        StartupLogo.HeightRequest =
            hasCompactHeight
                ? 116
                : 142;

        StartupLogo.WidthRequest =
            hasCompactHeight
                ? 136
                : 164;

        TopSpacer.HeightRequest =
            hasCompactHeight
                ? 28
                : DeviceInfo.Platform
                    == DevicePlatform.WinUI
                    ? 86
                    : 72;

        FooterContainer.IsVisible =
            !hasCompactHeight;
    }

    private async Task RunStartupAsync()
    {
        if (_isRunningStartup)
        {
            return;
        }

        _isRunningStartup = true;

        try
        {
            StartupOverlay.IsVisible = true;
            StartupOverlay.Opacity = 1;
            StartupOverlay.InputTransparent = false;

            StartupBrand.Opacity = 0;
            StartupBrand.Scale = 0.94;

            StartupProgressFill.ScaleX = 0;

            Task restoreSessionTask =
                _viewModel.TryRestoreSessionAsync();

            await Task.WhenAll(
                StartupBrand.FadeToAsync(
                    1,
                    420,
                    Easing.CubicOut),
                StartupBrand.ScaleToAsync(
                    1,
                    420,
                    Easing.CubicOut));

            Task progressTask =
                StartupProgressFill.ScaleXToAsync(
                    0.82,
                    850,
                    Easing.CubicInOut);

            await Task.WhenAll(
                restoreSessionTask,
                progressTask);

            await StartupProgressFill.ScaleXToAsync(
                1,
                220,
                Easing.CubicOut);

            await Task.Delay(
                120);

            Page? currentPage =
                Navigation.NavigationStack
                    .LastOrDefault();

            if (currentPage == this)
            {
                await StartupOverlay.FadeToAsync(
                    0,
                    220,
                    Easing.CubicOut);
            }
        }
        catch
        {
            // Una animación cancelada no debe impedir usar el login.
        }
        finally
        {
            StartupOverlay.Opacity = 0;
            StartupOverlay.IsVisible = false;
            StartupOverlay.InputTransparent = true;

            _isRunningStartup = false;
        }

        ContentPage? dashboardPage =
            _pendingDashboardPage;

        _pendingDashboardPage = null;

        if (dashboardPage is not null)
        {
            OpenDashboard(
                dashboardPage);

            return;
        }

        Page? visiblePage =
            Navigation.NavigationStack
                .LastOrDefault();

        if (visiblePage == this)
        {
            await ShowLoginContentAsync();
        }
    }

    private void OnAdminLoginSucceeded()
    {
        if (!_isRunningStartup)
        {
            UiInteractionFeedback.PlayHapticFeedback();
        }

        OpenDashboard(
            _adminDashboardPage);
    }

    private void OnOperatorLoginSucceeded()
    {
        if (!_isRunningStartup)
        {
            UiInteractionFeedback.PlayHapticFeedback();
        }

        OpenDashboard(
            _operatorDashboardPage);
    }

    private void OpenDashboard(
        ContentPage dashboardPage)
    {
        MainThread.BeginInvokeOnMainThread(
            async () =>
            {
                if (_isRunningStartup)
                {
                    _pendingDashboardPage =
                        dashboardPage;

                    return;
                }

                if (_isOpeningDashboard)
                {
                    return;
                }

                try
                {
                    _isOpeningDashboard = true;

                    Page? currentPage =
                        Navigation.NavigationStack
                            .LastOrDefault();

                    if (currentPage == dashboardPage)
                    {
                        return;
                    }

                    await AnimateLoginExitAsync();

                    await Navigation.PushAsync(
                        dashboardPage,
                        false);
                }
                catch (Exception ex)
                {
                    _viewModel.Message =
                        $"No se pudo abrir el panel: {ex.Message}";
                }
                finally
                {
                    LoginContent.Opacity = 1;
                    LoginContent.TranslationY = 0;
                    LoginContent.Scale = 1;

                    FooterContainer.Opacity = 1;

                    _isOpeningDashboard = false;
                }
            });
    }

    private void PrepareLoginEntrance()
    {
        LoginContent.Opacity = 0;
        LoginContent.TranslationY = 14;
        LoginContent.Scale = 0.99;

        FooterContainer.Opacity = 0;
    }

    private async Task ShowLoginContentAsync()
    {
        if (_isAnimatingLoginContent)
        {
            return;
        }

        if (_hasAnimatedLoginContent)
        {
            LoginContent.Opacity = 1;
            LoginContent.TranslationY = 0;
            LoginContent.Scale = 1;

            FooterContainer.Opacity = 1;

            return;
        }

        try
        {
            _isAnimatingLoginContent = true;
            _hasAnimatedLoginContent = true;

            Task footerAnimation =
                FooterContainer.IsVisible
                    ? FooterContainer.FadeToAsync(
                        1,
                        320,
                        Easing.CubicOut)
                    : Task.CompletedTask;

            await Task.WhenAll(
                LoginContent.FadeToAsync(
                    1,
                    280,
                    Easing.CubicOut),
                LoginContent.TranslateToAsync(
                    0,
                    0,
                    360,
                    Easing.CubicOut),
                LoginContent.ScaleToAsync(
                    1,
                    340,
                    Easing.CubicOut),
                footerAnimation);

            UiInteractionFeedback.EnableForPage(
                this);
        }
        catch
        {
            LoginContent.Opacity = 1;
            LoginContent.TranslationY = 0;
            LoginContent.Scale = 1;

            FooterContainer.Opacity = 1;
        }
        finally
        {
            _isAnimatingLoginContent = false;
        }
    }

    private async Task AnimateLoginExitAsync()
    {
        if (LoginContent.Opacity < 0.1)
        {
            return;
        }

        try
        {
            Task footerAnimation =
                FooterContainer.IsVisible
                    ? FooterContainer.FadeToAsync(
                        0,
                        110,
                        Easing.CubicIn)
                    : Task.CompletedTask;

            await Task.WhenAll(
                LoginContent.FadeToAsync(
                    0,
                    140,
                    Easing.CubicIn),
                LoginContent.TranslateToAsync(
                    0,
                    -8,
                    150,
                    Easing.CubicIn),
                LoginContent.ScaleToAsync(
                    0.99,
                    150,
                    Easing.CubicIn),
                footerAnimation);
        }
        catch
        {
            // La navegación debe continuar aunque se cancele la animación.
        }
    }

    private async void OnTogglePasswordVisibilityTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_isTogglingPassword)
        {
            return;
        }

        try
        {
            _isTogglingPassword = true;

            await UiInteractionFeedback.PlayAsync(
                sender,
                pressedScale: 0.92,
                pressedOpacity: 0.72);

            _isPasswordVisible =
                !_isPasswordVisible;

            PasswordEntry.IsPassword =
                !_isPasswordVisible;

            PasswordHiddenIcon.IsVisible =
                !_isPasswordVisible;

            PasswordVisibleIcon.IsVisible =
                _isPasswordVisible;

            VisualElement activeIcon =
                _isPasswordVisible
                    ? PasswordVisibleIcon
                    : PasswordHiddenIcon;

            activeIcon.Opacity = 0.35;
            activeIcon.Scale = 0.75;

            await Task.WhenAll(
                activeIcon.FadeToAsync(
                    1,
                    140,
                    Easing.CubicOut),
                activeIcon.ScaleToAsync(
                    1,
                    160,
                    Easing.CubicOut));
        }
        catch
        {
            PasswordHiddenIcon.Opacity = 1;
            PasswordHiddenIcon.Scale = 1;

            PasswordVisibleIcon.Opacity = 1;
            PasswordVisibleIcon.Scale = 1;
        }
        finally
        {
            _isTogglingPassword = false;
        }
    }

    private void ResetPasswordVisibility()
    {
        _isPasswordVisible = false;

        PasswordEntry.IsPassword = true;

        PasswordHiddenIcon.IsVisible = true;
        PasswordHiddenIcon.Opacity = 1;
        PasswordHiddenIcon.Scale = 1;

        PasswordVisibleIcon.IsVisible = false;
        PasswordVisibleIcon.Opacity = 1;
        PasswordVisibleIcon.Scale = 1;
    }

    private void OnEntryHandlerChanged(
        object? sender,
        EventArgs e)
    {
        if (sender is not Entry entry)
        {
            return;
        }

#if WINDOWS
        if (entry.Handler?.PlatformView
            is Microsoft.UI.Xaml.Controls.TextBox textBox)
        {
            var zeroThickness =
                new Microsoft.UI.Xaml.Thickness(0);

            var transparentBrush =
                new Microsoft.UI.Xaml.Media.SolidColorBrush(
                    Microsoft.UI.Colors.Transparent);

            textBox.Background =
                transparentBrush;

            textBox.BorderBrush =
                transparentBrush;

            textBox.BorderThickness =
                zeroThickness;

            textBox.Padding =
                zeroThickness;

            textBox.VerticalContentAlignment =
                Microsoft.UI.Xaml.VerticalAlignment.Center;

            textBox.Resources[
                "TextControlBorderThemeThickness"] =
                zeroThickness;

            textBox.Resources[
                "TextControlBorderThemeThicknessFocused"] =
                zeroThickness;

            textBox.Resources[
                "TextControlBorderBrush"] =
                transparentBrush;

            textBox.Resources[
                "TextControlBorderBrushFocused"] =
                transparentBrush;

            textBox.Resources[
                "TextControlBorderBrushPointerOver"] =
                transparentBrush;
        }

#elif ANDROID
        if (entry.Handler?.PlatformView
            is AndroidX.AppCompat.Widget.AppCompatEditText editText)
        {
            editText.BackgroundTintList =
                Android.Content.Res.ColorStateList.ValueOf(
                    Android.Graphics.Color.Transparent);

            editText.SetPadding(
                0,
                0,
                0,
                0);
        }

#elif IOS || MACCATALYST
        if (entry.Handler?.PlatformView
            is UIKit.UITextField textField)
        {
            textField.BorderStyle =
                UIKit.UITextBorderStyle.None;

            textField.BackgroundColor =
                UIKit.UIColor.Clear;
        }
#endif
    }
}