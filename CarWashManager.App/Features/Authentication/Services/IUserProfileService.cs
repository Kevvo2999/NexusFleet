using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Features.Authentication.Services;

public interface IUserProfileService
{
    Task<UserProfile> GetByIdAsync(
        string userId,
        string idToken,
        CancellationToken cancellationToken = default);
}