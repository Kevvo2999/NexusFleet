using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.WorkRecords.ViewModels;

namespace CarWashManager.App.Features.WorkRecords.Views;

public partial class PendingDeliveryEditPage : ContentPage
{
    private readonly PendingDeliveryEditViewModel _viewModel;

    private bool _isSaving;
    private bool _isNavigating;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public PendingDeliveryEditPage(
        PendingDeliveryEditViewModel viewModel)
    {
        InitializeComponent();

        _viewModel = viewModel;
        BindingContext = _viewModel;

        _viewModel.RecordUpdated +=
            OnRecordUpdated;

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

        EditContent.WidthRequest =
            contentWidth;

        ActionBar.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        EditContent.Padding =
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
                pressedOpacity: 0.86);

            await _viewModel.SaveAsync();
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al guardar la corrección operativa: {ex}");

            _viewModel.Message =
                "No se pudieron guardar las correcciones: " +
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
                $"Error al volver a entregas pendientes: {ex}");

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

    private async void OnRecordUpdated()
    {
        /*
         * Este evento ocurre dentro de SaveAsync, mientras _isSaving
         * todavía puede ser true. Por eso utiliza navegación propia.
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
                $"El registro se actualizó, pero no se pudo volver: {ex}");

            _viewModel.Message =
                "Los cambios se guardaron, pero no se pudo volver a la lista.";
        }
        finally
        {
            _isNavigating = false;
        }
    }

    private void PrepareEntranceAnimation()
    {
        EditContent.Opacity = 0;
        EditContent.TranslationY = 14;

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
                EditContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),
                EditContent.TranslateToAsync(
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
            EditContent.Opacity = 1;
            EditContent.TranslationY = 0;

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