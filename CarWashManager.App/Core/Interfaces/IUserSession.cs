using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Core.Interfaces;

public interface IUserSession
{
    string UserId { get; }

    string IdToken { get; }

    UserProfile? Profile { get; }

    bool IsAuthenticated { get; }

    DateTimeOffset? SessionStartedAt { get; }

    void Start(
        string userId,
        string idToken,
        UserProfile profile);

    void Clear();
}