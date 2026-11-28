using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.Authentication.Views;
using CarWashManager.App.Features.WorkRecords.ViewModels;
using CommunityToolkit.Maui.Behaviors;
using CommunityToolkit.Maui.Storage;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Maui.Graphics;

namespace CarWashManager.App.Features.WorkRecords.Views;

public partial class WorkRecordsListPage : ContentPage
{
    private readonly WorkRecordsListViewModel _viewModel;
    private readonly DeliveredRecordCorrectionPage
        _deliveredRecordCorrectionPage;
    private readonly IUserSession _userSession;
    private readonly IServiceProvider _serviceProvider;

    private bool _isLoadingPage;
    private bool _isOpeningCorrection;
    private bool _isNavigating;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public WorkRecordsListPage(
        WorkRecordsListViewModel viewModel,
        DeliveredRecordCorrectionPage deliveredRecordCorrectionPage,
        IUserSession userSession,
        IServiceProvider serviceProvider)
    {
        InitializeComponent();

        _viewModel = viewModel;
        _deliveredRecordCorrectionPage =
            deliveredRecordCorrectionPage;
        _userSession = userSession;
        _serviceProvider = serviceProvider;

        BindingContext = _viewModel;

        _viewModel.ReportGenerated +=
            OnReportGenerated;

        _viewModel.CorrectionRequested +=
            OnCorrectionRequested;

        _viewModel.ConfigureAdministrativeAccess(
            IsCurrentUserAdmin());

        PrepareEntranceAnimation();

        UiInteractionFeedback.EnableForPage(
            this);
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();

        _viewModel.ConfigureAdministrativeAccess(
            IsCurrentUserAdmin());

        UiInteractionFeedback.EnableForPage(
            this);

        Task entranceAnimationTask =
            PlayEntranceAnimationAsync();

        await LoadPageSafelyAsync();

        // Permite que las tarjetas del historial se materialicen.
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
                430);

        HistoryContent.WidthRequest =
            contentWidth;

        BottomNavigation.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 350
                ? 12
                : 16;

        HistoryContent.Padding =
            new Thickness(
                horizontalPadding,
                18,
                horizontalPadding,
                34);
    }

    private void PrepareEntranceAnimation()
    {
        HistoryContent.Opacity = 0;
        HistoryContent.TranslationY = 14;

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
                HistoryContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),
                HistoryContent.TranslateToAsync(
                    0,
                    0,
                    330,
                    Easing.CubicOut),
                BottomNavigation.FadeToAsync(
                    1,
                    300,
                    Easing.CubicOut),
                BottomNavigation.TranslateToAsync(
                    0,
                    0,
                    340,
                    Easing.CubicOut));
        }
        catch
        {
            HistoryContent.Opacity = 1;
            HistoryContent.TranslationY = 0;

            BottomNavigation.Opacity = 1;
            BottomNavigation.TranslationY = 0;
        }
    }

    private async Task AnimateFieldSelectionAsync(
        Border fieldBorder)
    {
        if (fieldBorder is null)
        {
            return;
        }

        try
        {
            fieldBorder.Stroke =
                new SolidColorBrush(
                    Color.FromArgb("#E13650"));

            await fieldBorder.ScaleToAsync(
                0.988,
                65,
                Easing.CubicOut);

            await fieldBorder.ScaleToAsync(
                1,
                110,
                Easing.CubicOut);

            await Task.Delay(
                80);
        }
        finally
        {
            fieldBorder.Scale = 1;

            fieldBorder.Stroke =
                new SolidColorBrush(
                    Color.FromArgb("#2B3239"));
        }
    }

    private async Task LoadPageSafelyAsync()
    {
        if (_isLoadingPage)
        {
            return;
        }

        try
        {
            _isLoadingPage = true;

            if (_viewModel.Companies.Count == 0)
            {
                await _viewModel
                    .LoadCompaniesCommand
                    .ExecuteAsync(null);
            }
            else
            {
                await _viewModel
                    .LoadRecordsCommand
                    .ExecuteAsync(null);
            }
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cargar el historial: {ex}");

            _viewModel.Message =
                "No se pudo cargar el historial: " +
                ex.Message;
        }
        finally
        {
            _isLoadingPage = false;
        }
    }

    private async void OnCompanyChanged(
        object? sender,
        EventArgs e)
    {
        Task animation =
            AnimateFieldSelectionAsync(
                CompanyFilterBorder);

        await RefreshRecordsSafelyAsync();
        await animation;
    }

    private async void OnReportTypeChanged(
        object? sender,
        EventArgs e)
    {
        Task animation =
            AnimateFieldSelectionAsync(
                ReportTypeFilterBorder);

        await RefreshRecordsSafelyAsync();
        await animation;
    }

    private async void OnDateFilterChanged(
        object? sender,
        DateChangedEventArgs e)
    {
        Border selectedField =
            sender switch
            {
                DatePicker datePicker
                    when ReferenceEquals(
                        datePicker,
                        DailyDatePicker) =>
                    DailyDateFieldBorder,

                DatePicker datePicker
                    when ReferenceEquals(
                        datePicker,
                        StartDatePicker) =>
                    StartDateFieldBorder,

                _ =>
                    EndDateFieldBorder
            };

        Task animation =
            AnimateFieldSelectionAsync(
                selectedField);

        await RefreshRecordsSafelyAsync();
        await animation;
    }

    private async Task RefreshRecordsSafelyAsync()
    {
        if (_isLoadingPage
            || _viewModel.IsBusy
            || _viewModel.SelectedCompany is null)
        {
            return;
        }

        try
        {
            await _viewModel
                .LoadRecordsCommand
                .ExecuteAsync(null);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al aplicar los filtros: {ex}");

            _viewModel.Message =
                "No se pudieron aplicar los filtros: " +
                ex.Message;
        }
    }

    private async void OnBackClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (_isNavigating
            || _isOpeningCorrection)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateBackSafelyAsync();
    }

    private async Task NavigateBackSafelyAsync()
    {
        if (_isNavigating
            || _isOpeningCorrection)
        {
            return;
        }

        if (Navigation.NavigationStack.Count <= 1)
        {
            await NavigateHomeSafelyAsync();
            return;
        }

        try
        {
            _isNavigating = true;

            await Navigation.PopAsync();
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

    /*
     * Estos eventos continúan enlazados desde el XAML.
     * Si el botón ya tiene TouchBehavior, solo agregamos vibración.
     * Si no lo tiene, se conserva la animación como respaldo.
     */
    private void OnActionButtonPressed(
        object? sender,
        EventArgs e)
    {
        if (sender is not Button button
            || !button.IsEnabled)
        {
            return;
        }

        UiInteractionFeedback.PlayHapticFeedback();

        bool hasTouchBehavior =
            button.Behaviors
                .OfType<TouchBehavior>()
                .Any();

        if (hasTouchBehavior)
        {
            return;
        }

        button.Scale = 0.975;
        button.Opacity = 0.82;
    }

    private async void OnActionButtonReleased(
        object? sender,
        EventArgs e)
    {
        if (sender is not Button button)
        {
            return;
        }

        bool hasTouchBehavior =
            button.Behaviors
                .OfType<TouchBehavior>()
                .Any();

        if (hasTouchBehavior)
        {
            return;
        }

        try
        {
            await Task.WhenAll(
                button.ScaleToAsync(
                    1,
                    110,
                    Easing.CubicOut),
                button.FadeToAsync(
                    1,
                    110,
                    Easing.CubicOut));
        }
        finally
        {
            button.Scale = 1;
            button.Opacity = 1;
        }
    }

    private async void OnCorrectionRequested(
        WorkRecord record)
    {
        if (_isOpeningCorrection
            || _isNavigating)
        {
            return;
        }

        if (!IsCurrentUserAdmin())
        {
            _viewModel.Message =
                "Solo la administradora puede corregir registros entregados.";

            return;
        }

        if (record is null
            || string.IsNullOrWhiteSpace(
                record.Id))
        {
            _viewModel.Message =
                "No se seleccionó un registro válido.";

            return;
        }

        if (record.Status !=
            WorkRecord.DeliveredStatus)
        {
            _viewModel.Message =
                "Solo pueden corregirse registros entregados.";

            return;
        }

        try
        {
            _isOpeningCorrection = true;
            _viewModel.Message = string.Empty;

            UiInteractionFeedback.PlayHapticFeedback();

            await _deliveredRecordCorrectionPage
                .InitializeAsync(record);

            await Navigation.PushAsync(
                _deliveredRecordCorrectionPage);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al abrir la corrección administrativa: {ex}");

            _viewModel.Message =
                "No se pudo abrir la corrección administrativa: " +
                ex.Message;
        }
        finally
        {
            _isOpeningCorrection = false;
        }
    }

    private async void OnReportGenerated(
        string temporaryFilePath)
    {
        try
        {
            if (string.IsNullOrWhiteSpace(
                    temporaryFilePath)
                || !File.Exists(
                    temporaryFilePath))
            {
                _viewModel.Message =
                    "No se encontró el archivo generado.";

                return;
            }

            string fileName =
                Path.GetFileName(
                    temporaryFilePath);

            await using FileStream sourceStream =
                File.OpenRead(
                    temporaryFilePath);

            FileSaverResult result =
                await FileSaver.Default.SaveAsync(
                    fileName,
                    sourceStream,
                    CancellationToken.None);

            if (result.IsSuccessful)
            {
                string savedPath =
                    string.IsNullOrWhiteSpace(
                        result.FilePath)
                        ? string.Empty
                        : $"\n{result.FilePath}";

                _viewModel.Message =
                    "Reporte guardado correctamente." +
                    savedPath;

                return;
            }

            string errorMessage =
                result.Exception?.Message
                ?? "La operación de guardado no se completó.";

            _viewModel.Message =
                "No se guardó el reporte: " +
                errorMessage;
        }
        catch (OperationCanceledException)
        {
            _viewModel.Message =
                "Se canceló el guardado del reporte.";
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al guardar el reporte: {ex}");

            _viewModel.Message =
                "No se pudo guardar el reporte: " +
                ex.Message;
        }
    }

    private async void OnHomeClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (_isNavigating
            || _isOpeningCorrection)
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
        if (_isNavigating
            || _isOpeningCorrection)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateToPageSafelyAsync(
            () =>
                _serviceProvider
                    .GetRequiredService<WorkRecordFormPage>());
    }

    private async void OnPendingDeliveriesClicked(
        object? sender,
        TappedEventArgs e)
    {
        if (_isNavigating
            || _isOpeningCorrection)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        await NavigateToPageSafelyAsync(
            () =>
                _serviceProvider
                    .GetRequiredService<PendingDeliveriesPage>());
    }

    private async Task NavigateHomeSafelyAsync()
    {
        if (_isNavigating
            || _isOpeningCorrection)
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
            || _isOpeningCorrection)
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
                navigationStack[
                    navigationStack.Count - 1],
                targetPage))
        {
            return;
        }

        while (navigationStack.Count > 1
               && !ReferenceEquals(
                   navigationStack[
                       navigationStack.Count - 2],
                   targetPage))
        {
            Page pageToRemove =
                navigationStack[
                    navigationStack.Count - 2];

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
                navigationStack[
                    navigationStack.Count - 2],
                targetPage))
        {
            await Navigation.PopAsync();
        }
    }

    private bool IsCurrentUserAdmin()
    {
        return string.Equals(
            _userSession.Profile?.Role,
            "admin",
            StringComparison.OrdinalIgnoreCase);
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
#endif
    }
}