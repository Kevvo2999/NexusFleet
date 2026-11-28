using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Core.Services;

public sealed class UserSession : IUserSession
{
    public string UserId { get; private set; } =
        string.Empty;

    public string IdToken { get; private set; } =
        string.Empty;

    public UserProfile? Profile { get; private set; }

    public DateTimeOffset? SessionStartedAt
    {
        get;
        private set;
    }

    public bool IsAuthenticated =>
        !string.IsNullOrWhiteSpace(UserId)
        && !string.IsNullOrWhiteSpace(IdToken)
        && Profile is not null;

    public void Start(
        string userId,
        string idToken,
        UserProfile profile)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(
            userId);

        ArgumentException.ThrowIfNullOrWhiteSpace(
            idToken);

        ArgumentNullException.ThrowIfNull(
            profile);

        UserId = userId;
        IdToken = idToken;
        Profile = profile;

        SessionStartedAt =
            DateTimeOffset.Now;
    }

    public void Clear()
    {
        UserId = string.Empty;
        IdToken = string.Empty;
        Profile = null;
        SessionStartedAt = null;
    }
}