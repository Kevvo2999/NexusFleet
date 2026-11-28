namespace CarWashManager.App.Core.Interfaces;

public interface ISecureSessionStorage
{
    Task SaveRefreshTokenAsync(
        string refreshToken);

    Task<string?> GetRefreshTokenAsync();

    void Clear();
}