using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Core.Interfaces;

public interface IExcelReportService
{
    Task<string> GenerateCompanyReportAsync(
        Company company,
        IReadOnlyList<WorkRecord> records,
        DateTime startDate,
        DateTime endDate,
        CancellationToken cancellationToken = default);
}