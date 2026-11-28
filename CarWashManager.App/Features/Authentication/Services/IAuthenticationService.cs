using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Features.Authentication.Services;

public interface IAuthenticationService
{
    Task<FirebaseAuthResponse> SignInAsync(
        string email,
        string password,
        CancellationToken cancellationToken = default);

    Task<FirebaseRefreshTokenResponse> RefreshTokenAsync(
        string refreshToken,
        CancellationToken cancellationToken = default);
}