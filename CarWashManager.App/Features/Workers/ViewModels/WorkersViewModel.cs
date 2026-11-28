using System.Collections.ObjectModel;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.Workers.ViewModels;

public partial class WorkersViewModel : ObservableObject
{
    private readonly IWorkerRepository _workerRepository;

    private readonly List<Worker> _allWorkers = [];

    private Worker? _editingWorker;

    public WorkersViewModel(
        IWorkerRepository workerRepository)
    {
        _workerRepository = workerRepository;
    }

    public ObservableCollection<Worker> Workers { get; } = [];

    [ObservableProperty]
    public partial string SearchText { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial string WorkerName { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool FormIsActive { get; set; } =
        true;

    [ObservableProperty]
    public partial bool IsEditing { get; set; }

    [ObservableProperty]
    public partial bool IsFormVisible { get; set; }

    [ObservableProperty]
    public partial bool IsBusy { get; set; }

    [ObservableProperty]
    public partial string Message { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial bool IsMessageSuccess { get; set; }

    [ObservableProperty]
    public partial int WorkerCount { get; set; }

    [ObservableProperty]
    public partial int VisibleCount { get; set; }

    public bool IsNotBusy =>
        !IsBusy;

    public bool IsCreating =>
        !IsEditing;

    public bool HasMessage =>
        !string.IsNullOrWhiteSpace(
            Message);

    public bool HasVisibleWorkers =>
        VisibleCount > 0;

    public bool ShowEmptyState =>
        !IsBusy
        && !HasVisibleWorkers;

    public bool IsSearchActive =>
        !string.IsNullOrWhiteSpace(
            SearchText);

    public string WorkerCountText
    {
        get
        {
            if (IsSearchActive)
            {
                return VisibleCount == 1
                    ? "1 COINCIDENCIA"
                    : $"{VisibleCount} COINCIDENCIAS";
            }

            return WorkerCount == 1
                ? "1 TRABAJADOR EN TOTAL"
                : $"{WorkerCount} TRABAJADORES EN TOTAL";
        }
    }

    public string EmptyStateTitle =>
        IsSearchActive
            ? "Sin coincidencias"
            : "No hay trabajadores registrados";

    public string EmptyStateDescription =>
        IsSearchActive
            ? "Prueba escribiendo otro nombre de trabajador."
            : "Registra al primer integrante del equipo operativo.";

    public string FormTitle =>
        IsEditing
            ? "Editar trabajador"
            : "Registrar trabajador";

    public string FormDescription =>
        IsEditing
            ? "Actualiza el nombre y el estado operativo."
            : "Agrega un integrante al equipo del lavadero.";

    public string SaveButtonText =>
        IsEditing
            ? "Guardar cambios"
            : "Registrar trabajador";

    [RelayCommand]
    private async Task LoadWorkersAsync()
    {
        if (IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            ClearMessage();

            IReadOnlyList<Worker> workers =
                await _workerRepository.GetAllAsync();

            _allWorkers.Clear();
            _allWorkers.AddRange(
                workers);

            SortAndApplyFilter();
        }
        catch (Exception ex)
        {
            _allWorkers.Clear();
            Workers.Clear();

            WorkerCount = 0;
            VisibleCount = 0;

            SetMessage(
                "No se pudieron cargar los trabajadores: " +
                ex.Message,
                false);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private void BeginAddWorker()
    {
        if (IsBusy)
        {
            return;
        }

        _editingWorker = null;

        WorkerName = string.Empty;
        FormIsActive = true;
        IsEditing = false;
        IsFormVisible = true;

        ClearMessage();
    }

    [RelayCommand]
    private void BeginEditWorker(
        Worker? worker)
    {
        if (worker is null
            || IsBusy)
        {
            return;
        }

        _editingWorker = worker;

        WorkerName = worker.FullName;
        FormIsActive = worker.IsActive;
        IsEditing = true;
        IsFormVisible = true;

        ClearMessage();
    }

    [RelayCommand]
    private void CancelForm()
    {
        if (IsBusy)
        {
            return;
        }

        CloseForm();
        ClearMessage();
    }

    [RelayCommand]
    private async Task SaveWorkerAsync()
    {
        if (IsBusy)
        {
            return;
        }

        string normalizedName =
            WorkerName.Trim();

        if (string.IsNullOrWhiteSpace(
                normalizedName))
        {
            SetMessage(
                "Ingresa el nombre del trabajador.",
                false);

            return;
        }

        bool duplicateExists =
            _allWorkers.Any(worker =>
                !string.Equals(
                    worker.Id,
                    _editingWorker?.Id,
                    StringComparison.Ordinal)
                && worker.FullName.Equals(
                    normalizedName,
                    StringComparison.OrdinalIgnoreCase));

        if (duplicateExists)
        {
            SetMessage(
                "Ya existe un trabajador registrado con ese nombre.",
                false);

            return;
        }

        try
        {
            IsBusy = true;
            ClearMessage();

            if (_editingWorker is null)
            {
                Worker newWorker = new()
                {
                    FullName = normalizedName,
                    IsActive = true
                };

                Worker createdWorker =
                    await _workerRepository.AddAsync(
                        newWorker);

                _allWorkers.Add(
                    createdWorker);

                CloseForm();
                SortAndApplyFilter();

                SetMessage(
                    "Trabajador registrado correctamente.",
                    true);
            }
            else
            {
                Worker updatedWorker = new()
                {
                    Id = _editingWorker.Id,
                    FullName = normalizedName,
                    IsActive = FormIsActive,
                    CreatedAt = _editingWorker.CreatedAt,
                    CreatedByUserId =
                        _editingWorker.CreatedByUserId
                };

                await _workerRepository.UpdateAsync(
                    updatedWorker);

                ReplaceWorker(
                    updatedWorker);

                CloseForm();
                SortAndApplyFilter();

                SetMessage(
                    "Trabajador actualizado correctamente.",
                    true);
            }
        }
        catch (Exception ex)
        {
            SetMessage(
                "No se pudo guardar el trabajador: " +
                ex.Message,
                false);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ToggleWorkerActiveAsync(
        Worker? worker)
    {
        if (worker is null
            || IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            ClearMessage();

            bool newStatus =
                !worker.IsActive;

            await _workerRepository.SetActiveAsync(
                worker.Id,
                newStatus);

            Worker updatedWorker = new()
            {
                Id = worker.Id,
                FullName = worker.FullName,
                IsActive = newStatus,
                CreatedAt = worker.CreatedAt,
                CreatedByUserId =
                    worker.CreatedByUserId
            };

            ReplaceWorker(
                updatedWorker);

            SortAndApplyFilter();

            SetMessage(
                newStatus
                    ? $"{updatedWorker.FullName} fue reactivado."
                    : $"{updatedWorker.FullName} fue dado de baja.",
                true);
        }
        catch (Exception ex)
        {
            SetMessage(
                "No se pudo cambiar el estado: " +
                ex.Message,
                false);
        }
        finally
        {
            IsBusy = false;
        }
    }

    private void ReplaceWorker(
        Worker updatedWorker)
    {
        int index =
            _allWorkers.FindIndex(worker =>
                worker.Id == updatedWorker.Id);

        if (index >= 0)
        {
            _allWorkers[index] =
                updatedWorker;
        }
    }

    private void SortAndApplyFilter()
    {
        List<Worker> orderedWorkers =
            _allWorkers
                .OrderByDescending(worker =>
                    worker.IsActive)
                .ThenBy(worker =>
                    worker.FullName)
                .ToList();

        _allWorkers.Clear();
        _allWorkers.AddRange(
            orderedWorkers);

        ApplyFilter();
    }

    private void ApplyFilter()
    {
        string normalizedSearch =
            SearchText.Trim();

        IEnumerable<Worker> filteredWorkers =
            _allWorkers;

        if (!string.IsNullOrWhiteSpace(
                normalizedSearch))
        {
            filteredWorkers =
                filteredWorkers.Where(worker =>
                    worker.FullName.Contains(
                        normalizedSearch,
                        StringComparison.OrdinalIgnoreCase));
        }

        Workers.Clear();

        foreach (Worker worker in filteredWorkers)
        {
            Workers.Add(worker);
        }

        WorkerCount =
            _allWorkers.Count;

        VisibleCount =
            Workers.Count;
    }

    private void CloseForm()
    {
        _editingWorker = null;

        WorkerName = string.Empty;
        FormIsActive = true;
        IsEditing = false;
        IsFormVisible = false;
    }

    private void SetMessage(
        string message,
        bool isSuccess)
    {
        IsMessageSuccess =
            isSuccess;

        Message =
            message;
    }

    private void ClearMessage()
    {
        Message =
            string.Empty;
    }

    partial void OnSearchTextChanged(
        string value)
    {
        ApplyFilter();

        OnPropertyChanged(
            nameof(IsSearchActive));

        OnPropertyChanged(
            nameof(WorkerCountText));

        OnPropertyChanged(
            nameof(EmptyStateTitle));

        OnPropertyChanged(
            nameof(EmptyStateDescription));
    }

    partial void OnIsEditingChanged(
        bool value)
    {
        OnPropertyChanged(
            nameof(IsCreating));

        OnPropertyChanged(
            nameof(FormTitle));

        OnPropertyChanged(
            nameof(FormDescription));

        OnPropertyChanged(
            nameof(SaveButtonText));
    }

    partial void OnIsBusyChanged(
        bool value)
    {
        OnPropertyChanged(
            nameof(IsNotBusy));

        OnPropertyChanged(
            nameof(ShowEmptyState));
    }

    partial void OnMessageChanged(
        string value)
    {
        OnPropertyChanged(
            nameof(HasMessage));
    }

    partial void OnWorkerCountChanged(
        int value)
    {
        OnPropertyChanged(
            nameof(WorkerCountText));

        OnPropertyChanged(
            nameof(EmptyStateTitle));

        OnPropertyChanged(
            nameof(EmptyStateDescription));
    }

    partial void OnVisibleCountChanged(
        int value)
    {
        OnPropertyChanged(
            nameof(HasVisibleWorkers));

        OnPropertyChanged(
            nameof(ShowEmptyState));

        OnPropertyChanged(
            nameof(WorkerCountText));
    }
}