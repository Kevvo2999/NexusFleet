using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.Authentication.Views;
using Microsoft.Extensions.DependencyInjection;

namespace CarWashManager.App.Features.WorkRecords.Views;

public partial class DeliveryConfirmationPage : ContentPage
{
    private readonly IServiceProvider _serviceProvider;

    private bool _isNavigating;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public DeliveryConfirmationPage(
        IServiceProvider serviceProvider)
    {
        InitializeComponent();

        _serviceProvider =
            serviceProvider;

        PrepareEntranceAnimation();

        UiInteractionFeedback.EnableForPage(
            this);
    }

    public void Initialize(
        WorkRecord deliveredRecord)
    {
        ArgumentNullException.ThrowIfNull(
            deliveredRecord);

        BindingContext =
            deliveredRecord;

        // La misma instancia puede utilizarse para otra entrega.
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

        ConfirmationContent.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        ConfirmationContent.Padding =
            new Thickness(
                horizontalPadding,
                52,
                horizontalPadding,
                34);
    }

    private async void OnViewHistoryClicked(
        object? sender,
        EventArgs e)
    {
        if (_isNavigating)
        {
            return;
        }

        try
        {
            _isNavigating =
                true;

            await UiInteractionFeedback.PlayAsync(
                sender,
                pressedScale: 0.98,
                pressedOpacity: 0.86);

            WorkRecordsListPage? existingHistoryPage =
                Navigation.NavigationStack
                    .OfType<WorkRecordsListPage>()
                    .LastOrDefault();

            if (existingHistoryPage is not null)
            {
                await ReturnToExistingPageAsync(
                    existingHistoryPage);

                return;
            }

            WorkRecordsListPage historyPage =
                _serviceProvider
                    .GetRequiredService<WorkRecordsListPage>();

            await Navigation.PushAsync(
                historyPage);

            /*
             * La confirmación ya cumplió su propósito.
             * Se retira para no volver a una entrega finalizada.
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
                $"Error al abrir el historial: {ex}");

            await DisplayAlertAsync(
                "No se pudo abrir el historial",
                ex.Message,
                "Aceptar");
        }
        finally
        {
            _isNavigating =
                false;
        }
    }

    private async void OnReturnHomeClicked(
        object? sender,
        EventArgs e)
    {
        if (_isNavigating)
        {
            return;
        }

        try
        {
            _isNavigating =
                true;

            await UiInteractionFeedback.PlayAsync(
                sender,
                pressedScale: 0.98,
                pressedOpacity: 0.86);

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
                await Navigation.PopToRootAsync();
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al volver al inicio: {ex}");

            await DisplayAlertAsync(
                "No se pudo volver al inicio",
                ex.Message,
                "Aceptar");
        }
        finally
        {
            _isNavigating =
                false;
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
        ConfirmationContent.Opacity = 0;
        ConfirmationContent.TranslationY = 18;
        ConfirmationContent.Scale = 0.985;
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
                ConfirmationContent.FadeToAsync(
                    1,
                    280,
                    Easing.CubicOut),
                ConfirmationContent.TranslateToAsync(
                    0,
                    0,
                    360,
                    Easing.CubicOut),
                ConfirmationContent.ScaleToAsync(
                    1,
                    340,
                    Easing.CubicOut));
        }
        catch
        {
            ConfirmationContent.Opacity = 1;
            ConfirmationContent.TranslationY = 0;
            ConfirmationContent.Scale = 1;
        }
    }
}