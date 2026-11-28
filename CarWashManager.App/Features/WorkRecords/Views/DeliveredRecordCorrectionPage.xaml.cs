using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.WorkRecords.ViewModels;

namespace CarWashManager.App.Features.WorkRecords.Views;

public partial class DeliveredRecordCorrectionPage : ContentPage
{
    private readonly DeliveredRecordCorrectionViewModel _viewModel;

    private bool _isSaving;
    private bool _isNavigating;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public DeliveredRecordCorrectionPage(
        DeliveredRecordCorrectionViewModel viewModel)
    {
        InitializeComponent();

        _viewModel = viewModel;
        BindingContext = _viewModel;

        _viewModel.CorrectionSaved +=
            OnCorrectionSaved;

        NavigationPage.SetHasBackButton(
            this,
            false);

        PrepareEntranceAnimation();

        UiInteractionFeedback.EnableForPage(
            this);
    }

    public async Task InitializeAsync(
        WorkRecord record)
    {
        ArgumentNullException.ThrowIfNull(
            record);

        await _viewModel.InitializeAsync(
            record);

        _hasPlayedEntranceAnimation = false;

        PrepareEntranceAnimation();

        UiInteractionFeedback.EnableForPage(
            this);
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();

        UiInteractionFeedback.EnableForPage(
            this);

        await PlayEntranceAnimationAsync();

        UiInteractionFeedback.EnableForPage(
            this);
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

        CorrectionContent.WidthRequest =
            contentWidth;

        ActionBar.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        CorrectionContent.Padding =
            new Thickness(
                horizontalPadding,
                18,
                horizontalPadding,
                30);

        ActionBar.Padding =
            new Thickness(
                horizontalPadding,
                12,
                horizontalPadding,
                16);
    }

    private async void OnSaveClicked(
        object? sender,
        EventArgs e)
    {
        if (_isSaving
            || _isNavigating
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
                pressedOpacity: 0.84);

            await _viewModel.SaveAsync();
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al guardar la corrección administrativa: {ex}");

            _viewModel.Message =
                "No se pudo guardar la corrección: " +
                ex.Message;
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
        if (!CanNavigateManually())
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateBackSafelyAsync();
    }

    private async void OnCancelClicked(
        object? sender,
        EventArgs e)
    {
        if (!CanNavigateManually())
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateBackSafelyAsync();
    }

    private bool CanNavigateManually()
    {
        return !_isNavigating
               && !_isSaving
               && !_viewModel.IsBusy;
    }

    private async Task NavigateBackSafelyAsync()
    {
        if (!CanNavigateManually())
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
                $"Error al volver al historial: {ex}");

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

    private async void OnCorrectionSaved()
    {
        /*
         * Este evento se produce durante SaveAsync, por lo que no
         * utiliza el bloqueo manual de _isSaving.
         */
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
            Debug.WriteLine(
                $"La corrección se guardó, pero no se pudo volver: {ex}");

            _viewModel.Message =
                "La corrección se guardó, pero no se pudo volver al historial.";
        }
        finally
        {
            _isNavigating = false;
        }
    }

    private void PrepareEntranceAnimation()
    {
        CorrectionContent.Opacity = 0;
        CorrectionContent.TranslationY = 14;

        ActionBar.Opacity = 0;
        ActionBar.TranslationY = 10;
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
                CorrectionContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),
                CorrectionContent.TranslateToAsync(
                    0,
                    0,
                    330,
                    Easing.CubicOut),
                ActionBar.FadeToAsync(
                    1,
                    300,
                    Easing.CubicOut),
                ActionBar.TranslateToAsync(
                    0,
                    0,
                    340,
                    Easing.CubicOut));
        }
        catch
        {
            CorrectionContent.Opacity = 1;
            CorrectionContent.TranslationY = 0;

            ActionBar.Opacity = 1;
            ActionBar.TranslationY = 0;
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
        else if (view.Handler.PlatformView
                 is Android.Widget.Spinner spinner)
        {
            spinner.Background = null;

            spinner.SetPadding(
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