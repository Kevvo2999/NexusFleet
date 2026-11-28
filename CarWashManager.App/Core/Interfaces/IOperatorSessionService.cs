using System.Threading;
using System.Threading.Tasks;
using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Core.Interfaces;

public interface IOperatorSessionService
{
    Task RecordCurrentSessionAsync(
        CancellationToken cancellationToken = default);

    Task<OperatorSessionInfo?> GetLatestAsync(
        CancellationToken cancellationToken = default);
}