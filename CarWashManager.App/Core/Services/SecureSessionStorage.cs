using CarWashManager.App.Core.Interfaces;
using Microsoft.Maui.Storage;

namespace CarWashManager.App.Core.Services;

public sealed class SecureSessionStorage
    : ISecureSessionStorage
{
    private const string RefreshTokenKey =
        "firebase_refresh_token";

    public async Task SaveRefreshTokenAsync(
        string refreshToken)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(
            refreshToken);

        await SecureStorage.Default.SetAsync(
            RefreshTokenKey,
            refreshToken.Trim());
    }

    public async Task<string?> GetRefreshTokenAsync()
    {
        try
        {
            string? refreshToken =
                await SecureStorage.Default.GetAsync(
                    RefreshTokenKey);

            return string.IsNullOrWhiteSpace(refreshToken)
                ? null
                : refreshToken;
        }
        catch
        {
            // Elimina cualquier valor dañado o ilegible.
            SecureStorage.Default.Remove(
                RefreshTokenKey);

            return null;
        }
    }

    public void Clear()
    {
        SecureStorage.Default.Remove(
            RefreshTokenKey);
    }
}