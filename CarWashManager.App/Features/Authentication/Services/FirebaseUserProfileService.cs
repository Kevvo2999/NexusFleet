using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using CarWashManager.App.Core.Constants;
using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Features.Authentication.Services;

public sealed class FirebaseUserProfileService : IUserProfileService
{
    private readonly HttpClient _httpClient;

    public FirebaseUserProfileService(HttpClient httpClient)
    {
        _httpClient = httpClient;
    }

    public async Task<UserProfile> GetByIdAsync(
        string userId,
        string idToken,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(userId))
            throw new ArgumentException("El identificador del usuario es obligatorio.");

        if (string.IsNullOrWhiteSpace(idToken))
            throw new ArgumentException("El token de autenticación es obligatorio.");

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/users/" +
            Uri.EscapeDataString(userId);

        using var request = new HttpRequestMessage(
            HttpMethod.Get,
            url);

        request.Headers.Authorization =
            new AuthenticationHeaderValue("Bearer", idToken);

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        if (response.StatusCode == HttpStatusCode.NotFound)
        {
            throw new InvalidOperationException(
                "No existe un perfil asociado a este usuario.");
        }

        if (response.StatusCode is
            HttpStatusCode.Unauthorized or
            HttpStatusCode.Forbidden)
        {
            throw new InvalidOperationException(
                "No tienes autorización para consultar este perfil.");
        }

        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(
                "No fue posible consultar el perfil del usuario.");
        }

        using JsonDocument document = JsonDocument.Parse(json);

        JsonElement fields = document.RootElement
            .GetProperty("fields");

        return new UserProfile
        {
            Id = userId,
            FullName = GetString(fields, "fullName"),
            Email = GetString(fields, "email"),
            Role = GetString(fields, "role"),
            IsActive = GetBoolean(fields, "isActive")
        };
    }

    private static string GetString(
        JsonElement fields,
        string fieldName)
    {
        if (!fields.TryGetProperty(
            fieldName,
            out JsonElement field))
        {
            return string.Empty;
        }

        if (!field.TryGetProperty(
            "stringValue",
            out JsonElement value))
        {
            return string.Empty;
        }

        return value.GetString() ?? string.Empty;
    }

    private static bool GetBoolean(
        JsonElement fields,
        string fieldName)
    {
        if (!fields.TryGetProperty(
            fieldName,
            out JsonElement field))
        {
            return false;
        }

        if (!field.TryGetProperty(
            "booleanValue",
            out JsonElement value))
        {
            return false;
        }

        return value.GetBoolean();
    }
}