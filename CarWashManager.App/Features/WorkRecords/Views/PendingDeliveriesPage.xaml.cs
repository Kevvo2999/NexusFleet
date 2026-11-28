using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.Authentication.Views;
using CarWashManager.App.Features.WorkRecords.ViewModels;
using Microsoft.Extensions.DependencyInjection;

namespace CarWashManager.App.Features.WorkRecords.Views;

public partial class PendingDeliveriesPage : ContentPage
{
    private readonly PendingDeliveriesViewModel _viewModel;
    private readonly PendingDeliveryEditPage _pendingDeliveryEditPage;
    private readonly DeliveryCompletionPage _deliveryCompletionPage;
    private readonly WorkRecordsListPage _workRecordsListPage;
    private readonly IServiceProvider _serviceProvider;

    private bool _isLoadingPage;
    private bool _isOpeningEdit;
    private bool _isOpeningDelivery;
    private bool _isNavigating;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public PendingDeliveriesPage(
        PendingDeliveriesViewModel viewModel,
        PendingDeliveryEditPage pendingDeliveryEditPage,
        DeliveryCompletionPage deliveryCompletionPage,
        WorkRecordsListPage workRecordsListPage,
        IServiceProvider serviceProvider)
    {
        InitializeComponent();

        _viewModel = viewModel;
        _pendingDeliveryEditPage = pendingDeliveryEditPage;
        _deliveryCompletionPage = deliveryCompletionPage;
        _workRecordsListPage = workRecordsListPage;
        _serviceProvider = serviceProvider;

        BindingContext = _viewModel;

        _viewModel.EditRequested +=
            OnEditRequested;

        _viewModel.DeliveryRequested +=
            OnDeliveryRequested;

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

        await LoadPageAsync();

        // Permite que las tarjetas de la colección se dibujen primero.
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

        PendingCollection.WidthRequest =
            contentWidth;

        BottomNavigation.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        PendingHeader.Padding =
            new Thickness(
                horizontalPadding,
                16,
                horizontalPadding,
                18);
    }

    private async Task LoadPageAsync()
    {
        if (_isLoadingPage)
        {
            return;
        }

        try
        {
            _isLoadingPage = true;

            await _viewModel
                .LoadCommand
                .ExecuteAsync(null);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cargar las entregas pendientes: {ex}");

            _viewModel.Message =
                "No se pudieron cargar los vehículos pendientes: " +
                ex.Message;
        }
        finally
        {
            _isLoadingPage = false;
        }
    }

    private async void OnEditRequested(
        WorkRecord record)
    {
        if (_isOpeningEdit
            || _isOpeningDelivery
            || _isNavigating)
        {
            return;
        }

        try
        {
            _isOpeningEdit = true;

            UiInteractionFeedback.PlayHapticFeedback();

            if (record.Status !=
                WorkRecord.PendingDeliveryStatus)
            {
                _viewModel.Message =
                    "Este vehículo ya no está pendiente de entrega.";

                return;
            }

            await _pendingDeliveryEditPage
                .InitializeAsync(record);

            await Navigation.PushAsync(
                _pendingDeliveryEditPage);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al abrir la edición del vehículo: {ex}");

            _viewModel.Message =
                "No se pudo abrir la edición del vehículo: " +
                ex.Message;
        }
        finally
        {
            _isOpeningEdit = false;
        }
    }

    private async void OnDeliveryRequested(
        WorkRecord record)
    {
        if (_isOpeningDelivery
            || _isOpeningEdit
            || _isNavigating)
        {
            return;
        }

        try
        {
            _isOpeningDelivery = true;

            UiInteractionFeedback.PlayHapticFeedback();

            if (record.Status !=
                WorkRecord.PendingDeliveryStatus)
            {
                _viewModel.Message =
                    "Este vehículo ya no está pendiente de entrega.";

                return;
            }

            _deliveryCompletionPage.Initialize(
                record);

            await Navigation.PushAsync(
                _deliveryCompletionPage);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al abrir el registro de entrega: {ex}");

            _viewModel.Message =
                "No se pudo abrir el registro de entrega: " +
                ex.Message;
        }
        finally
        {
            _isOpeningDelivery = false;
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

        await NavigateHomeSafelyAsync();
    }

    private async void OnRegisterClicked(
        object? sender,
        TappedEventArgs e)
    {
        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateToPageSafelyAsync(
            () =>
                _serviceProvider
                    .GetRequiredService<WorkRecordFormPage>());
    }

    private async void OnWorkHistoryClicked(
        object? sender,
        TappedEventArgs e)
    {
        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateToPageSafelyAsync(
            () => _workRecordsListPage);
    }

    private async Task NavigateBackSafelyAsync()
    {
        if (_isNavigating
            || _isOpeningEdit
            || _isOpeningDelivery)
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
                $"Error al volver: {ex}");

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

    private async Task NavigateHomeSafelyAsync()
    {
        if (_isNavigating
            || _isOpeningEdit
            || _isOpeningDelivery)
        {
            return;
        }

        try
        {
            _isNavigating = true;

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
            _isNavigating = false;
        }
    }

    private async Task NavigateToPageSafelyAsync<TPage>(
        Func<TPage> pageFactory)
        where TPage : Page
    {
        if (_isNavigating
            || _isOpeningEdit
            || _isOpeningDelivery)
        {
            return;
        }

        try
        {
            _isNavigating = true;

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
                pageFactory();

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
            _isNavigating = false;
        }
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
        PendingHeader.Opacity = 0;
        PendingHeader.TranslationY = 12;

        PendingCollection.Opacity = 0;
        PendingCollection.TranslationY = 16;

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
                PendingHeader.FadeToAsync(
                    1,
                    230,
                    Easing.CubicOut),
                PendingHeader.TranslateToAsync(
                    0,
                    0,
                    280,
                    Easing.CubicOut),
                PendingCollection.FadeToAsync(
                    1,
                    280,
                    Easing.CubicOut),
                PendingCollection.TranslateToAsync(
                    0,
                    0,
                    340,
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
            PendingHeader.Opacity = 1;
            PendingHeader.TranslationY = 0;

            PendingCollection.Opacity = 1;
            PendingCollection.TranslationY = 0;

            BottomNavigation.Opacity = 1;
            BottomNavigation.TranslationY = 0;
        }
    }

    private void OnSearchEntryHandlerChanged(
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