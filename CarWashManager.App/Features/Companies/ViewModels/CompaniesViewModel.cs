using System.Collections.ObjectModel;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace CarWashManager.App.Features.Companies.ViewModels;

public partial class CompaniesViewModel : ObservableObject
{
    private readonly ICompanyRepository _companyRepository;

    private readonly List<Company> _allCompanies = [];

    private Company? _editingCompany;

    public CompaniesViewModel(
        ICompanyRepository companyRepository)
    {
        _companyRepository = companyRepository;
    }

    public ObservableCollection<Company> Companies { get; } = [];

    [ObservableProperty]
    public partial string SearchText { get; set; } =
        string.Empty;

    [ObservableProperty]
    public partial string CompanyName { get; set; } =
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
    public partial int CompanyCount { get; set; }

    [ObservableProperty]
    public partial int VisibleCount { get; set; }

    public bool IsNotBusy =>
        !IsBusy;

    public bool HasMessage =>
        !string.IsNullOrWhiteSpace(
            Message);

    public bool HasVisibleCompanies =>
        VisibleCount > 0;

    public bool ShowEmptyState =>
        !IsBusy
        && !HasVisibleCompanies;

    public bool IsSearchActive =>
        !string.IsNullOrWhiteSpace(
            SearchText);

    public string CompanyCountText
    {
        get
        {
            if (IsSearchActive)
            {
                return VisibleCount == 1
                    ? "1 COINCIDENCIA"
                    : $"{VisibleCount} COINCIDENCIAS";
            }

            return CompanyCount == 1
                ? "1 EMPRESA REGISTRADA"
                : $"{CompanyCount} EMPRESAS REGISTRADAS";
        }
    }

    public string EmptyStateTitle =>
        IsSearchActive
            ? "Sin coincidencias"
            : "No hay empresas registradas";

    public string EmptyStateDescription =>
        IsSearchActive
            ? "Prueba escribiendo otro nombre de empresa."
            : "Registra la primera empresa Rent a Car para comenzar.";

    public string FormTitle =>
        IsEditing
            ? "Editar empresa"
            : "Nueva empresa";

    public string FormDescription =>
        IsEditing
            ? "Actualiza la información y el estado operativo."
            : "Registra una empresa cliente del lavadero.";

    public string SaveButtonText =>
        IsEditing
            ? "Guardar cambios"
            : "Registrar empresa";

    [RelayCommand]
    private async Task LoadCompaniesAsync()
    {
        if (IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            ClearMessage();

            IReadOnlyList<Company> companies =
                await _companyRepository.GetAllAsync();

            _allCompanies.Clear();

            _allCompanies.AddRange(
                companies);

            SortAndApplyFilter();
        }
        catch (Exception ex)
        {
            _allCompanies.Clear();
            Companies.Clear();

            CompanyCount = 0;
            VisibleCount = 0;

            SetMessage(
                "No se pudieron cargar las empresas: " +
                ex.Message,
                false);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private void BeginAddCompany()
    {
        if (IsBusy)
        {
            return;
        }

        _editingCompany = null;

        CompanyName = string.Empty;
        FormIsActive = true;
        IsEditing = false;
        IsFormVisible = true;

        ClearMessage();
    }

    [RelayCommand]
    private void StartEditCompany(
        Company? company)
    {
        if (company is null
            || IsBusy)
        {
            return;
        }

        _editingCompany = company;

        CompanyName = company.Name;
        FormIsActive = company.IsActive;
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
    private async Task SaveCompanyAsync()
    {
        if (IsBusy)
        {
            return;
        }

        string normalizedName =
            CompanyName.Trim();

        if (string.IsNullOrWhiteSpace(
                normalizedName))
        {
            SetMessage(
                "Ingresa el nombre de la empresa.",
                false);

            return;
        }

        bool alreadyExists =
            _allCompanies.Any(company =>
                !string.Equals(
                    company.Id,
                    _editingCompany?.Id,
                    StringComparison.Ordinal)
                && company.Name.Equals(
                    normalizedName,
                    StringComparison.OrdinalIgnoreCase));

        if (alreadyExists)
        {
            SetMessage(
                "Ya existe otra empresa con ese nombre.",
                false);

            return;
        }

        try
        {
            IsBusy = true;
            ClearMessage();

            if (_editingCompany is null)
            {
                Company newCompany = new()
                {
                    Name = normalizedName,
                    IsActive = FormIsActive
                };

                Company createdCompany =
                    await _companyRepository.AddAsync(
                        newCompany);

                _allCompanies.Add(
                    createdCompany);

                CloseForm();
                SortAndApplyFilter();

                SetMessage(
                    "Empresa registrada correctamente.",
                    true);
            }
            else
            {
                Company updatedCompany = new()
                {
                    Id = _editingCompany.Id,
                    Name = normalizedName,
                    IsActive = FormIsActive,
                    CreatedAt = _editingCompany.CreatedAt,
                    CreatedByUserId =
                        _editingCompany.CreatedByUserId
                };

                await _companyRepository.UpdateAsync(
                    updatedCompany);

                ReplaceCompany(
                    updatedCompany);

                CloseForm();
                SortAndApplyFilter();

                SetMessage(
                    "Empresa actualizada correctamente.",
                    true);
            }
        }
        catch (Exception ex)
        {
            SetMessage(
                "No se pudo guardar la empresa: " +
                ex.Message,
                false);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ToggleCompanyStatusAsync(
        Company? company)
    {
        if (company is null
            || IsBusy)
        {
            return;
        }

        try
        {
            IsBusy = true;
            ClearMessage();

            Company updatedCompany = new()
            {
                Id = company.Id,
                Name = company.Name,
                IsActive = !company.IsActive,
                CreatedAt = company.CreatedAt,
                CreatedByUserId =
                    company.CreatedByUserId
            };

            await _companyRepository.UpdateAsync(
                updatedCompany);

            ReplaceCompany(
                updatedCompany);

            SortAndApplyFilter();

            SetMessage(
                updatedCompany.IsActive
                    ? $"{updatedCompany.Name} fue activada."
                    : $"{updatedCompany.Name} fue desactivada.",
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

    private void ReplaceCompany(
        Company updatedCompany)
    {
        int index =
            _allCompanies.FindIndex(company =>
                company.Id == updatedCompany.Id);

        if (index >= 0)
        {
            _allCompanies[index] =
                updatedCompany;
        }
    }

    private void SortAndApplyFilter()
    {
        List<Company> orderedCompanies =
            _allCompanies
                .OrderByDescending(company =>
                    company.IsActive)
                .ThenBy(company =>
                    company.Name)
                .ToList();

        _allCompanies.Clear();
        _allCompanies.AddRange(
            orderedCompanies);

        ApplyFilter();
    }

    private void ApplyFilter()
    {
        string normalizedSearch =
            SearchText.Trim();

        IEnumerable<Company> filteredCompanies =
            _allCompanies;

        if (!string.IsNullOrWhiteSpace(
                normalizedSearch))
        {
            filteredCompanies =
                filteredCompanies.Where(company =>
                    company.Name.Contains(
                        normalizedSearch,
                        StringComparison.OrdinalIgnoreCase));
        }

        Companies.Clear();

        foreach (Company company in filteredCompanies)
        {
            Companies.Add(company);
        }

        CompanyCount =
            _allCompanies.Count;

        VisibleCount =
            Companies.Count;
    }

    private void CloseForm()
    {
        _editingCompany = null;

        CompanyName = string.Empty;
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
            nameof(CompanyCountText));

        OnPropertyChanged(
            nameof(EmptyStateTitle));

        OnPropertyChanged(
            nameof(EmptyStateDescription));
    }

    partial void OnIsEditingChanged(
        bool value)
    {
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

    partial void OnCompanyCountChanged(
        int value)
    {
        OnPropertyChanged(
            nameof(CompanyCountText));

        OnPropertyChanged(
            nameof(EmptyStateTitle));

        OnPropertyChanged(
            nameof(EmptyStateDescription));
    }

    partial void OnVisibleCountChanged(
        int value)
    {
        OnPropertyChanged(
            nameof(HasVisibleCompanies));

        OnPropertyChanged(
            nameof(ShowEmptyState));

        OnPropertyChanged(
            nameof(CompanyCountText));
    }
}