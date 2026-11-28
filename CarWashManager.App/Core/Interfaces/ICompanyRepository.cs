using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Core.Interfaces;

public interface ICompanyRepository
{
    Task<IReadOnlyList<Company>> GetAllAsync(
        CancellationToken cancellationToken = default);

    Task<IReadOnlyList<Company>> GetActiveAsync(
        CancellationToken cancellationToken = default);

    Task<Company?> GetByIdAsync(
        string id,
        CancellationToken cancellationToken = default);

    Task<Company> AddAsync(
        Company company,
        CancellationToken cancellationToken = default);

    Task UpdateAsync(
        Company company,
        CancellationToken cancellationToken = default);
}