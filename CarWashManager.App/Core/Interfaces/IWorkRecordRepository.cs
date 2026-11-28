using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Core.Interfaces;

public interface IWorkRecordRepository
{
    Task<IReadOnlyList<WorkRecord>> GetByCompanyAsync(
        string companyId,
        CancellationToken cancellationToken = default);

    Task<IReadOnlyList<WorkRecord>> GetByCompanyAndDateRangeAsync(
        string companyId,
        DateTime startDate,
        DateTime endDate,
        CancellationToken cancellationToken = default);

    /*
     * Obtiene únicamente los vehículos pendientes de entrega
     * pertenecientes a una empresa.
     *
     * Se reutiliza GetByCompanyAsync para no requerir una consulta
     * adicional ni un índice nuevo en Firestore.
     */
    async Task<IReadOnlyList<WorkRecord>>
        GetPendingDeliveryByCompanyAsync(
            string companyId,
            CancellationToken cancellationToken = default)
    {
        IReadOnlyList<WorkRecord> companyRecords =
            await GetByCompanyAsync(
                companyId,
                cancellationToken);

        return companyRecords
            .Where(record =>
                record.Status ==
                WorkRecord.PendingDeliveryStatus)
            .OrderBy(record => record.ServiceDate)
            .ThenBy(record => record.CreatedAt)
            .ToList();
    }

    Task<WorkRecord?> GetByIdAsync(
        string id,
        CancellationToken cancellationToken = default);

    Task<WorkRecord> AddAsync(
        WorkRecord workRecord,
        CancellationToken cancellationToken = default);

    Task UpdateAsync(
        WorkRecord workRecord,
        CancellationToken cancellationToken = default);
}