using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.Authentication.Views;
using CarWashManager.App.Features.WorkRecords.ViewModels;
using Microsoft.Extensions.DependencyInjection;

namespace CarWashManager.App.Features.WorkRecords.Views;

public partial class DeliveryCompletionPage : ContentPage
{
    private const int SignatureWidth = 600;
    private const int SignatureHeight = 250;

    private const int MaximumSignatureSizeInBytes =
        300_000;

    private readonly DeliveryCompletionViewModel _viewModel;
    private readonly IServiceProvider _serviceProvider;

    private bool _isCompletingDelivery;
    private bool _isNavigating;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public DeliveryCompletionPage(
        DeliveryCompletionViewModel viewModel,
        IServiceProvider serviceProvider)
    {
        InitializeComponent();

        _viewModel = viewModel;
        _serviceProvider = serviceProvider;

        BindingContext = _viewModel;

        _viewModel.DeliveryCompleted +=
            OnDeliveryCompleted;

        PrepareEntranceAnimation();

        UiInteractionFeedback.EnableForPage(
            this);
    }

    public void Initialize(
        WorkRecord record)
    {
        ArgumentNullException.ThrowIfNull(record);

        DeliverySignatureDrawingView.Clear();

        CloseSignerOptions();

        _viewModel.Initialize(
            record);

        SignerTypeText.Text =
            "Selecciona quién recibe";

        // Permite reproducir la entrada cada vez que se confirma un vehículo.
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

        _lastPageWidth =
            width;

        double contentWidth =
            Math.Min(
                width,
                390);

        DeliveryContent.WidthRequest =
            contentWidth;

        BottomNavigation.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        DeliveryContent.Padding =
            new Thickness(
                horizontalPadding,
                18,
                horizontalPadding,
                30);
    }

    private async void OnClearSignatureClicked(
        object? sender,
        EventArgs e)
    {
        if (_viewModel.IsBusy
            || _isCompletingDelivery
            || _isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender,
            pressedScale: 0.98,
            pressedOpacity: 0.78);

        DeliverySignatureDrawingView.Clear();

        _viewModel.Message =
            string.Empty;
    }

    private async void OnSignerSelectorTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_viewModel.IsBusy
            || _isCompletingDelivery
            || _isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        bool shouldOpen =
            !SignerOptionsPanel.IsVisible;

        SignerOptionsPanel.IsVisible =
            shouldOpen;

        try
        {
            await SignerMenuChevron.RotateToAsync(
                shouldOpen
                    ? 180
                    : 0,
                140,
                Easing.CubicOut);
        }
        catch
        {
            SignerMenuChevron.Rotation =
                shouldOpen
                    ? 180
                    : 0;
        }

        if (shouldOpen)
        {
            UiInteractionFeedback.EnableForPage(
                this);
        }
    }

    private async void OnCompanyEmployeeSignerTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_viewModel.IsBusy
            || _isCompletingDelivery
            || _isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        SelectSignerType(
            "Trabajador de la empresa");
    }

    private async void OnOwnerSignerTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_viewModel.IsBusy
            || _isCompletingDelivery
            || _isNavigating)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        SelectSignerType(
            "Propietaria del lavadero");
    }

    private void SelectSignerType(
        string signerType)
    {
        if (_viewModel.IsBusy
            || _isCompletingDelivery
            || _isNavigating)
        {
            return;
        }

        _viewModel.SelectedSignerType =
            signerType;

        SignerTypeText.Text =
            signerType;

        CloseSignerOptions();
    }

    private void CloseSignerOptions()
    {
        SignerOptionsPanel.IsVisible =
            false;

        SignerMenuChevron.Rotation =
            0;
    }

    private async void OnCompleteDeliveryClicked(
        object? sender,
        EventArgs e)
    {
        if (_isCompletingDelivery
            || _viewModel.IsBusy
            || _isNavigating)
        {
            return;
        }

        try
        {
            _isCompletingDelivery =
                true;

            await UiInteractionFeedback.PlayAsync(
                sender,
                pressedScale: 0.98,
                pressedOpacity: 0.86);

            if (DeliverySignatureDrawingView.Lines.Count == 0)
            {
                _viewModel.Message =
                    "La firma es obligatoria para completar la entrega.";

                return;
            }

            await using Stream signatureStream =
                await DeliverySignatureDrawingView.GetImageStream(
                    desiredWidth: SignatureWidth,
                    desiredHeight: SignatureHeight);

            using var memoryStream =
                new MemoryStream();

            await signatureStream.CopyToAsync(
                memoryStream);

            byte[] signatureBytes =
                memoryStream.ToArray();

            if (signatureBytes.Length == 0)
            {
                _viewModel.Message =
                    "No se pudo procesar la firma.";

                return;
            }

            if (signatureBytes.Length >
                MaximumSignatureSizeInBytes)
            {
                _viewModel.Message =
                    "La firma es demasiado grande. " +
                    "Límpiala e intenta nuevamente.";

                return;
            }

            string signatureImageBase64 =
                Convert.ToBase64String(
                    signatureBytes);

            await _viewModel.CompleteDeliveryAsync(
                signatureImageBase64);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al completar la entrega: {ex}");

            _viewModel.Message =
                "No se pudo completar la entrega: " +
                ex.Message;
        }
        finally
        {
            _isCompletingDelivery =
                false;
        }
    }

    /*
     * Este evento ya no regresa directamente a la lista.
     * Ahora abre la pantalla de confirmación.
     */
    private async void OnDeliveryCompleted()
    {
        DeliverySignatureDrawingView.Clear();

        await OpenDeliveryConfirmationAsync();
    }

    private async Task OpenDeliveryConfirmationAsync()
    {
        if (_isNavigating)
        {
            return;
        }

        try
        {
            _isNavigating =
                true;

            if (_viewModel.SelectedRecord is null)
            {
                _viewModel.Message =
                    "La entrega se guardó, pero no fue posible generar su resumen.";

                return;
            }

            DeliveryConfirmationPage confirmationPage =
                _serviceProvider
                    .GetRequiredService<DeliveryConfirmationPage>();

            confirmationPage.Initialize(
                _viewModel.SelectedRecord);

            await Navigation.PushAsync(
                confirmationPage);

            /*
             * El formulario ya completado se elimina de la pila.
             * Esto impide confirmar dos veces el mismo registro.
             */
            if (Navigation.NavigationStack.Contains(this))
            {
                Navigation.RemovePage(
                    this);
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al abrir la confirmación de entrega: {ex}");

            _viewModel.Message =
                "La entrega se guardó, pero no se pudo abrir el resumen: " +
                ex.Message;
        }
        finally
        {
            _isNavigating =
                false;
        }
    }

    private async void OnBackClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (!CanNavigate())
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateBackSafelyAsync();
    }

    private async void OnReturnToListClicked(
        object? sender,
        EventArgs e)
    {
        if (!CanNavigate())
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateBackSafelyAsync();
    }

    private async void OnHomeClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (!CanNavigate())
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateHomeSafelyAsync();
    }

    private async void OnRegisterClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (!CanNavigate())
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateToPageSafelyAsync<
            WorkRecordFormPage>();
    }

    private async void OnWorkHistoryClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (!CanNavigate())
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateToPageSafelyAsync<
            WorkRecordsListPage>();
    }

    private async Task NavigateBackSafelyAsync()
    {
        if (!CanNavigate())
        {
            return;
        }

        try
        {
            _isNavigating =
                true;

            if (Navigation.NavigationStack.Count > 1)
            {
                await Navigation.PopAsync();
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al volver a entregas: {ex}");

            await DisplayAlertAsync(
                "No se pudo volver",
                ex.Message,
                "Aceptar");
        }
        finally
        {
            _isNavigating =
                false;
        }
    }

    private async Task NavigateHomeSafelyAsync()
    {
        if (!CanNavigate())
        {
            return;
        }

        try
        {
            _isNavigating =
                true;

            Page? dashboardPage =
                Navigation.NavigationStack
                    .LastOrDefault(
                        page =>
                            page is AdminDashboardPage
                            || page is OperatorDashboardPage);

            if (dashboardPage is not null)
            {
                await ReturnToExistingPageAsync(
                    dashboardPage);
            }
            else if (Navigation.NavigationStack.Count > 1)
            {
                await Navigation.PopAsync();
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al volver al panel: {ex}");

            await DisplayAlertAsync(
                "No se pudo abrir el inicio",
                ex.Message,
                "Aceptar");
        }
        finally
        {
            _isNavigating =
                false;
        }
    }

    private async Task NavigateToPageSafelyAsync<TPage>()
        where TPage : Page
    {
        if (!CanNavigate())
        {
            return;
        }

        try
        {
            _isNavigating =
                true;

            TPage? existingPage =
                Navigation.NavigationStack
                    .OfType<TPage>()
                    .LastOrDefault();

            if (existingPage is not null)
            {
                await ReturnToExistingPageAsync(
                    existingPage);

                return;
            }

            TPage page =
                _serviceProvider
                    .GetRequiredService<TPage>();

            await Navigation.PushAsync(
                page);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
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

    private bool CanNavigate()
    {
        return !_isNavigating
               && !_isCompletingDelivery
               && !_viewModel.IsBusy;
    }

    private async Task ReturnToExistingPageAsync(
        Page targetPage)
    {
        IReadOnlyList<Page> navigationStack =
            Navigation.NavigationStack;

        if (navigationStack.Count == 0
            || ReferenceEquals(
                navigationStack[navigationStack.Count - 1],
                targetPage))
        {
            return;
        }

        while (navigationStack.Count > 1
               && !ReferenceEquals(
                   navigationStack[navigationStack.Count - 2],
                   targetPage))
        {
            Page pageToRemove =
                navigationStack[navigationStack.Count - 2];

            if (ReferenceEquals(
                    pageToRemove,
                    navigationStack[0]))
            {
                break;
            }

            Navigation.RemovePage(
                pageToRemove);

            navigationStack =
                Navigation.NavigationStack;
        }

        if (navigationStack.Count > 1
            && ReferenceEquals(
                navigationStack[navigationStack.Count - 2],
                targetPage))
        {
            await Navigation.PopAsync();
        }
    }

    private void PrepareEntranceAnimation()
    {
        DeliveryContent.Opacity = 0;
        DeliveryContent.TranslationY = 14;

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
                DeliveryContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),
                DeliveryContent.TranslateToAsync(
                    0,
                    0,
                    330,
                    Easing.CubicOut),
                BottomNavigation.FadeToAsync(
                    1,
                    320,
                    Easing.CubicOut),
                BottomNavigation.TranslateToAsync(
                    0,
                    0,
                    340,
                    Easing.CubicOut));
        }
        catch
        {
            DeliveryContent.Opacity = 1;
            DeliveryContent.TranslationY = 0;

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
#endif
    }
}