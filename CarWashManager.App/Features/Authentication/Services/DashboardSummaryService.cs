using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Features.Authentication.Services;

public sealed record DashboardSummary(
    int RegisteredToday,
    int DeliveredToday,
    int Pending,
    int ActiveCompanies,
    int ActiveWorkers);

public sealed class DashboardSummaryService
{
    private readonly ICompanyRepository _companyRepository;
    private readonly IWorkerRepository _workerRepository;
    private readonly IWorkRecordRepository _workRecordRepository;

    public DashboardSummaryService(
        ICompanyRepository companyRepository,
        IWorkerRepository workerRepository,
        IWorkRecordRepository workRecordRepository)
    {
        _companyRepository = companyRepository;
        _workerRepository = workerRepository;
        _workRecordRepository = workRecordRepository;
    }

    public async Task<DashboardSummary> GetAsync(
        bool includeAdministrativeMetrics,
        CancellationToken cancellationToken = default)
    {
        Task<IReadOnlyList<Company>> companiesTask =
            _companyRepository.GetAllAsync(
                cancellationToken);

        Task<IReadOnlyList<Worker>> workersTask =
            includeAdministrativeMetrics
                ? _workerRepository.GetAllAsync(
                    cancellationToken)
                : Task.FromResult<IReadOnlyList<Worker>>(
                    Array.Empty<Worker>());

        await Task.WhenAll(
            companiesTask,
            workersTask);

        IReadOnlyList<Company> companies =
            await companiesTask;

        IReadOnlyList<Worker> workers =
            await workersTask;

        IReadOnlyList<WorkRecord> records =
            await LoadWorkRecordsAsync(
                companies,
                cancellationToken);

        DateTime today =
            DateTime.Today;

        int registeredToday =
            records.Count(record =>
                ToLocalDate(record.CreatedAt)
                == today);

        int deliveredToday =
            records.Count(record =>
                record.DeliveredAt.HasValue
                && ToLocalDate(
                    record.DeliveredAt.Value)
                == today);

        int pending =
            records.Count(record =>
                record.Status.Equals(
                    WorkRecord.PendingDeliveryStatus,
                    StringComparison.OrdinalIgnoreCase));

        int activeCompanies =
            companies.Count(company =>
                company.IsActive);

        int activeWorkers =
            includeAdministrativeMetrics
                ? workers.Count(worker =>
                    worker.IsActive)
                : 0;

        return new DashboardSummary(
            registeredToday,
            deliveredToday,
            pending,
            activeCompanies,
            activeWorkers);
    }

    private async Task<IReadOnlyList<WorkRecord>>
        LoadWorkRecordsAsync(
            IReadOnlyList<Company> companies,
            CancellationToken cancellationToken)
    {
        Task<IReadOnlyList<WorkRecord>>[] tasks =
            companies
                .Where(company =>
                    !string.IsNullOrWhiteSpace(company.Id))
                .Select(company =>
                    _workRecordRepository.GetByCompanyAsync(
                        company.Id,
                        cancellationToken))
                .ToArray();

        if (tasks.Length == 0)
        {
            return Array.Empty<WorkRecord>();
        }

        IReadOnlyList<WorkRecord>[] recordsByCompany =
            await Task.WhenAll(tasks);

        return recordsByCompany
            .SelectMany(records => records)
            .GroupBy(record => record.Id)
            .Select(group => group.First())
            .ToList();
    }

    private static DateTime ToLocalDate(
        DateTime value)
    {
        return value.Kind == DateTimeKind.Unspecified
            ? value.Date
            : value.ToLocalTime().Date;
    }
}