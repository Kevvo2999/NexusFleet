using System.Diagnostics;
using CarWashManager.App.Core.Helpers;
using CarWashManager.App.Data.Entities;
using CarWashManager.App.Features.Workers.ViewModels;

namespace CarWashManager.App.Features.Workers.Views;

public partial class WorkersPage : ContentPage
{
    private readonly WorkersViewModel _viewModel;

    private bool _isLoadingPage;
    private bool _isChangingStatus;
    private bool _isNavigating;
    private bool _isAnimatingForm;
    private bool _hasPlayedEntranceAnimation;

    private double _lastPageWidth = -1;

    public WorkersPage(
        WorkersViewModel viewModel)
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

        // Permite que las tarjetas se dibujen antes de aplicarles interacción.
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

        WorkersContent.WidthRequest =
            contentWidth;

        WorkerFormSheet.WidthRequest =
            contentWidth;

        double horizontalPadding =
            contentWidth < 340
                ? 12
                : 16;

        WorkersContent.Padding =
            new Thickness(
                horizontalPadding,
                18,
                horizontalPadding,
                36);

        WorkerFormSheet.Padding =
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
                .LoadWorkersCommand
                .ExecuteAsync(null);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cargar los trabajadores: {ex}");

            _viewModel.IsMessageSuccess = false;
            _viewModel.Message =
                "No se pudieron cargar los trabajadores: " +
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
            await CloseWorkerFormAsync();
            return;
        }

        await NavigateBackSafelyAsync();
    }

    private async void OnNewWorkerTapped(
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
            .BeginAddWorkerCommand
            .Execute(null);

        await Task.Yield();

        await AnimateWorkerFormInAsync();
    }

    private async void OnEditWorkerTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_viewModel.IsBusy
            || _isChangingStatus
            || _isNavigating
            || _isAnimatingForm
            || e.Parameter is not Worker worker)
        {
            return;
        }

        await UiInteractionFeedback.PlayAsync(
            sender);

        _viewModel
            .BeginEditWorkerCommand
            .Execute(worker);

        await Task.Yield();

        await AnimateWorkerFormInAsync();
    }

    private async void OnToggleWorkerStatusTapped(
        object? sender,
        TappedEventArgs e)
    {
        if (_isChangingStatus
            || _isAnimatingForm
            || _viewModel.IsBusy
            || e.Parameter is not Worker worker)
        {
            return;
        }

        string title =
            worker.IsActive
                ? "Dar de baja"
                : "Reactivar trabajador";

        string action =
            worker.IsActive
                ? "Dar de baja"
                : "Reactivar";

        string message =
            worker.IsActive
                ? $"¿Quieres dar de baja a {worker.FullName}? Ya no aparecerá en los registros nuevos."
                : $"¿Quieres reactivar a {worker.FullName}? Volverá a estar disponible en los registros nuevos.";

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
                .ToggleWorkerActiveCommand
                .ExecuteAsync(worker);

            await Task.Yield();

            UiInteractionFeedback.EnableForPage(
                this);
        }
        catch (Exception ex)
        {
            Debug.WriteLine(
                $"Error al cambiar el estado del trabajador: {ex}");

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

        await CloseWorkerFormAsync();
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

        await CloseWorkerFormAsync();
    }

    private async Task AnimateWorkerFormInAsync()
    {
        if (_isAnimatingForm
            || !_viewModel.IsFormVisible)
        {
            return;
        }

        try
        {
            _isAnimatingForm = true;

            WorkerFormSheet.Opacity = 0;
            WorkerFormSheet.TranslationY = 30;
            WorkerFormSheet.Scale = 0.99;

            await Task.WhenAll(
                WorkerFormSheet.FadeToAsync(
                    1,
                    180,
                    Easing.CubicOut),
                WorkerFormSheet.TranslateToAsync(
                    0,
                    0,
                    260,
                    Easing.CubicOut),
                WorkerFormSheet.ScaleToAsync(
                    1,
                    240,
                    Easing.CubicOut));

            UiInteractionFeedback.EnableForPage(
                this);
        }
        catch
        {
            WorkerFormSheet.Opacity = 1;
            WorkerFormSheet.TranslationY = 0;
            WorkerFormSheet.Scale = 1;
        }
        finally
        {
            _isAnimatingForm = false;
        }
    }

    private async Task CloseWorkerFormAsync()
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
                WorkerFormSheet.FadeToAsync(
                    0,
                    120,
                    Easing.CubicIn),
                WorkerFormSheet.TranslateToAsync(
                    0,
                    24,
                    150,
                    Easing.CubicIn),
                WorkerFormSheet.ScaleToAsync(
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

            WorkerFormSheet.Opacity = 1;
            WorkerFormSheet.TranslationY = 0;
            WorkerFormSheet.Scale = 1;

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
        WorkersContent.Opacity = 0;
        WorkersContent.TranslationY = 14;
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
                WorkersContent.FadeToAsync(
                    1,
                    260,
                    Easing.CubicOut),
                WorkersContent.TranslateToAsync(
                    0,
                    0,
                    330,
                    Easing.CubicOut));
        }
        catch
        {
            WorkersContent.Opacity = 1;
            WorkersContent.TranslationY = 0;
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