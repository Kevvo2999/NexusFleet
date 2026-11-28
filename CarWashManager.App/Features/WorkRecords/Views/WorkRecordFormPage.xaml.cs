using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Features.WorkRecords.ViewModels;

namespace CarWashManager.App.Features.WorkRecords.Views;

public partial class WorkRecordFormPage : ContentPage
{
    private readonly WorkRecordFormViewModel _viewModel;
    private readonly PendingDeliveriesPage _pendingDeliveriesPage;
    private readonly WorkRecordsListPage _workRecordsListPage;

    private bool _isNavigating;
    private bool _isSaving;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public WorkRecordFormPage(
        WorkRecordFormViewModel viewModel,
        PendingDeliveriesPage pendingDeliveriesPage,
        WorkRecordsListPage workRecordsListPage)
    {
        InitializeComponent();

        _viewModel = viewModel;
        _pendingDeliveriesPage = pendingDeliveriesPage;
        _workRecordsListPage = workRecordsListPage;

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

        await _viewModel
            .LoadCompaniesCommand
            .ExecuteAsync(null);

        // Detecta controles que hayan aparecido después de cargar los datos.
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

        FormContent.WidthRequest =
            contentWidth;

        BottomNavigation.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        FormContent.Padding =
            new Thickness(
                horizontalPadding,
                16,
                horizontalPadding,
                30);
    }

    private async void OnSaveRecordClicked(
        object? sender,
        EventArgs e)
    {
        if (_isSaving
            || _viewModel.IsBusy)
        {
            return;
        }

        try
        {
            _isSaving = true;

            await UiInteractionFeedback.PlayAsync(
                sender,
                pressedScale: 0.98,
                pressedOpacity: 0.86);

            await _viewModel.SaveAsync();
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine(
                $"Error al registrar el vehículo: {ex}");

            _viewModel.IsMessageSuccess = false;
            _viewModel.Message =
                $"No se pudo registrar el vehículo: {ex.Message}";
        }
        finally
        {
            _isSaving = false;
        }
    }

    private async void OnBackClicked(
        object? sender,
        TappedEventArgs e)
    {
        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateBackSafelyAsync();
    }

    private async void OnHomeClicked(
        object? sender,
        TappedEventArgs e)
    {
        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateBackSafelyAsync();
    }

    private async void OnPendingDeliveriesClicked(
        object? sender,
        TappedEventArgs e)
    {
        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateSafelyAsync(
            _pendingDeliveriesPage);
    }

    private async void OnWorkHistoryClicked(
        object? sender,
        TappedEventArgs e)
    {
        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateSafelyAsync(
            _workRecordsListPage);
    }

    private async Task NavigateBackSafelyAsync()
    {
        if (_isNavigating)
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
            System.Diagnostics.Debug.WriteLine(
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

    private async Task NavigateSafelyAsync(
        Page page)
    {
        if (_isNavigating)
        {
            return;
        }

        try
        {
            _isNavigating = true;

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
            _isNavigating = false;
        }
    }

    private void PrepareEntranceAnimation()
    {
        FormContent.Opacity = 0;
        FormContent.TranslationY = 14;

        BottomNavigation.Opacity = 0;
        BottomNavigation.TranslationY = 10;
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
                FormContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),
                FormContent.TranslateToAsync(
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
            FormContent.Opacity = 1;
            FormContent.TranslationY = 0;

            BottomNavigation.Opacity = 1;
            BottomNavigation.TranslationY = 0;
        }
    }

    private void OnBorderlessControlHandlerChanged(
        object? sender,
        EventArgs e)
    {
        if (sender is not View view
            || view.Handler?.PlatformView is null)
        {
            return;
        }

#if WINDOWS
        var transparentBrush =
            new Microsoft.UI.Xaml.Media.SolidColorBrush(
                Microsoft.UI.Colors.Transparent);

        var zeroThickness =
            new Microsoft.UI.Xaml.Thickness(0);

        if (view.Handler.PlatformView
            is Microsoft.UI.Xaml.Controls.TextBox textBox)
        {
            textBox.Background =
                transparentBrush;

            textBox.BorderBrush =
                transparentBrush;

            textBox.BorderThickness =
                zeroThickness;

            textBox.Padding =
                zeroThickness;

            textBox.VerticalContentAlignment =
                sender is Editor
                    ? Microsoft.UI.Xaml.VerticalAlignment.Top
                    : Microsoft.UI.Xaml.VerticalAlignment.Center;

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
        else if (view.Handler.PlatformView
                 is Microsoft.UI.Xaml.Controls.ComboBox comboBox)
        {
            comboBox.Background =
                transparentBrush;

            comboBox.BorderBrush =
                transparentBrush;

            comboBox.BorderThickness =
                zeroThickness;

            comboBox.Padding =
                zeroThickness;
        }
        else if (view.Handler.PlatformView
                 is Microsoft.UI.Xaml.Controls.CalendarDatePicker datePicker)
        {
            datePicker.Background =
                transparentBrush;

            datePicker.BorderBrush =
                transparentBrush;

            datePicker.BorderThickness =
                zeroThickness;

            datePicker.Padding =
                zeroThickness;
        }

#elif ANDROID
        if (view.Handler.PlatformView
            is Android.Widget.EditText editText)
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
        if (view.Handler.PlatformView
            is UIKit.UITextField textField)
        {
            textField.BorderStyle =
                UIKit.UITextBorderStyle.None;

            textField.BackgroundColor =
                UIKit.UIColor.Clear;
        }
        else if (view.Handler.PlatformView
                 is UIKit.UITextView textView)
        {
            textView.BackgroundColor =
                UIKit.UIColor.Clear;

            textView.TextContainerInset =
                UIKit.UIEdgeInsets.Zero;

            textView.TextContainer.LineFragmentPadding =
                0;
        }
#endif
    }
}