using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.Companies.ViewModels;

namespace CarWashManager.App.Features.Companies.Views;

public partial class CompaniesPage : ContentPage
{
    private readonly CompaniesViewModel _viewModel;

    private bool _isLoadingPage;
    private bool _isChangingStatus;
    private bool _isNavigating;
    private bool _isAnimatingForm;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public CompaniesPage(
        CompaniesViewModel viewModel)
    {
        InitializeComponent();

        _viewModel = viewModel;
        BindingContext = _viewModel;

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

        await LoadPageSafelyAsync();

        // Permite que las tarjetas de empresas se dibujen.
        await Task.Yield();

        UiInteractionFeedback.EnableForPage(
            this);

        await entranceAnimationTask;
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
            || Math.Abs(width - _lastPageWidth) < 0.5)
        {
            return;
        }

        _lastPageWidth = width;

        double contentWidth =
            Math.Min(
                width,
                390);

        CompaniesContent.WidthRequest =
            contentWidth;

        CompanyFormSheet.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        CompaniesContent.Padding =
            new Thickness(
                horizontalPadding,
                18,
                horizontalPadding,
                36);

        CompanyFormSheet.Padding =
            new Thickness(
                horizontalPadding + 4,
                20,
                horizontalPadding + 4,
                24);
    }

    private async Task LoadPageSafelyAsync()
    {
        if (_isLoadingPage
            || _viewModel.IsBusy)
        {
            return;
        }

        try
        {
            _isLoadingPage = true;

            await _viewModel
                .LoadCompaniesCommand
                .ExecuteAsync(null);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cargar las empresas: {ex}");

            _viewModel.IsMessageSuccess = false;
            _viewModel.Message =
                "No se pudieron cargar las empresas: " +
                ex.Message;
        }
        finally
        {
            _isLoadingPage = false;
        }
    }

    private async void OnBackClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (_isNavigating
            || _isChangingStatus)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        if (_viewModel.IsFormVisible)
        {
            await CloseCompanyFormAsync();
            return;
        }

        await NavigateBackSafelyAsync();
    }

    private async void OnNewCompanyTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_viewModel.IsBusy
            || _isChangingStatus
            || _isNavigating
            || _isAnimatingForm)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        _viewModel
            .BeginAddCompanyCommand
            .Execute(null);

        await Task.Yield();

        await AnimateCompanyFormInAsync();
    }

    private async void OnEditCompanyTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_viewModel.IsBusy
            || _isChangingStatus
            || _isNavigating
            || _isAnimatingForm
            || e.Parameter is not Company company)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        _viewModel
            .StartEditCompanyCommand
            .Execute(company);

        await Task.Yield();

        await AnimateCompanyFormInAsync();
    }

    private async void OnToggleCompanyStatusTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_isChangingStatus
            || _isAnimatingForm
            || _viewModel.IsBusy
            || e.Parameter is not Company company)
        {
            return;
        }

        string title =
            company.IsActive
                ? "Desactivar empresa"
                : "Activar empresa";

        string action =
            company.IsActive
                ? "Desactivar"
                : "Activar";

        string message =
            company.IsActive
                ? $"¿Quieres desactivar {company.Name}? Ya no aparecerá en los registros nuevos."
                : $"¿Quieres activar {company.Name}? Volverá a estar disponible en los registros nuevos.";

        try
        {
            _isChangingStatus = true;

            await UiInteractionFeedback.PlayAsync(
                sender);

            bool confirmed =
                await DisplayAlertAsync(
                    title,
                    message,
                    action,
                    "Cancelar");

            if (!confirmed)
            {
                return;
            }

            await _viewModel
                .ToggleCompanyStatusCommand
                .ExecuteAsync(company);

            await Task.Yield();

            UiInteractionFeedback.EnableForPage(
                this);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cambiar el estado de la empresa: {ex}");

            _viewModel.IsMessageSuccess = false;
            _viewModel.Message =
                "No se pudo cambiar el estado: " +
                ex.Message;
        }
        finally
        {
            _isChangingStatus = false;
        }
    }

    private async void OnFormScrimTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_isAnimatingForm
            || _viewModel.IsBusy)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await CloseCompanyFormAsync();
    }

    private async void OnCloseFormTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_isAnimatingForm
            || _viewModel.IsBusy)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await CloseCompanyFormAsync();
    }

    private async Task AnimateCompanyFormInAsync()
    {
        if (_isAnimatingForm
            || !_viewModel.IsFormVisible)
        {
            return;
        }

        try
        {
            _isAnimatingForm = true;

            CompanyFormSheet.Opacity = 0;
            CompanyFormSheet.TranslationY = 30;
            CompanyFormSheet.Scale = 0.99;

            await Task.WhenAll(
                CompanyFormSheet.FadeToAsync(
                    1,
                    180,
                    Easing.CubicOut),
                CompanyFormSheet.TranslateToAsync(
                    0,
                    0,
                    260,
                    Easing.CubicOut),
                CompanyFormSheet.ScaleToAsync(
                    1,
                    240,
                    Easing.CubicOut));

            UiInteractionFeedback.EnableForPage(
                this);
        }
        catch
        {
            CompanyFormSheet.Opacity = 1;
            CompanyFormSheet.TranslationY = 0;
            CompanyFormSheet.Scale = 1;
        }
        finally
        {
            _isAnimatingForm = false;
        }
    }

    private async Task CloseCompanyFormAsync()
    {
        if (_isAnimatingForm)
        {
            return;
        }

        if (!_viewModel.IsFormVisible)
        {
            _viewModel
                .CancelFormCommand
                .Execute(null);

            return;
        }

        try
        {
            _isAnimatingForm = true;

            await Task.WhenAll(
                CompanyFormSheet.FadeToAsync(
                    0,
                    120,
                    Easing.CubicIn),
                CompanyFormSheet.TranslateToAsync(
                    0,
                    24,
                    150,
                    Easing.CubicIn),
                CompanyFormSheet.ScaleToAsync(
                    0.99,
                    140,
                    Easing.CubicIn));
        }
        catch
        {
            // El formulario se cerrará igualmente en finally.
        }
        finally
        {
            _viewModel
                .CancelFormCommand
                .Execute(null);

            CompanyFormSheet.Opacity = 1;
            CompanyFormSheet.TranslationY = 0;
            CompanyFormSheet.Scale = 1;

            _isAnimatingForm = false;
        }
    }

    private async Task NavigateBackSafelyAsync()
    {
        if (_isNavigating
            || _isChangingStatus
            || _isAnimatingForm)
        {
            return;
        }

        try
        {
            _isNavigating = true;

            if (Navigation.NavigationStack.Count > 1)
            {
                await Navigation.PopAsync();
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al volver al panel: {ex}");

            await DisplayAlertAsync(
                "No se pudo volver",
                ex.Message,
                "Aceptar");
        }
        finally
        {
            _isNavigating = false;
        }
    }

    private void PrepareEntranceAnimation()
    {
        CompaniesContent.Opacity = 0;
        CompaniesContent.TranslationY = 14;
    }

    private async Task PlayEntranceAnimationAsync()
    {
        if (_hasPlayedEntranceAnimation)
        {
            return;
        }

        _hasPlayedEntranceAnimation = true;

        try
        {
            await Task.WhenAll(
                CompaniesContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),
                CompaniesContent.TranslateToAsync(
                    0,
                    0,
                    330,
                    Easing.CubicOut));
        }
        catch
        {
            CompaniesContent.Opacity = 1;
            CompaniesContent.TranslationY = 0;
        }
    }

    private void OnSearchEntryHandlerChanged(
        object? sender,
        EventArgs e)
    {
        if (sender is not Entry entry
            || entry.Handler?.PlatformView is null)
        {
            return;
        }

#if WINDOWS
        if (entry.Handler.PlatformView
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
        if (entry.Handler.PlatformView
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
        if (entry.Handler.PlatformView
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