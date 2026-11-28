using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Core.Interfaces;

public interface IWorkerRepository
{
    Task<IReadOnlyList<Worker>> GetAllAsync(
        CancellationToken cancellationToken = default);

    Task<IReadOnlyList<Worker>> GetActiveAsync(
        CancellationToken cancellationToken = default);

    Task<Worker?> GetByIdAsync(
        string workerId,
        CancellationToken cancellationToken = default);

    Task<Worker> AddAsync(
        Worker worker,
        CancellationToken cancellationToken = default);

    Task UpdateAsync(
        Worker worker,
        CancellationToken cancellationToken = default);

    Task SetActiveAsync(
        string workerId,
        bool isActive,
        CancellationToken cancellationToken = default);
}