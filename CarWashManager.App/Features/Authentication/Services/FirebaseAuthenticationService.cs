using System.Net.Http.Json;
using System.Text.Json;
using CarWashManager.App.Core.Constants;
using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Features.Authentication.Services;

public sealed class FirebaseAuthenticationService
    : IAuthenticationService
{
    private readonly HttpClient _httpClient;

    public FirebaseAuthenticationService(
        HttpClient httpClient)
    {
        _httpClient = httpClient;
    }

    public async Task<FirebaseAuthResponse> SignInAsync(
        string email,
        string password,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(email))
        {
            throw new ArgumentException(
                "Debes ingresar el correo electrónico.");
        }

        if (string.IsNullOrWhiteSpace(password))
        {
            throw new ArgumentException(
                "Debes ingresar la contraseña.");
        }

        string url =
            $"{FirebaseSettings.AuthBaseUrl}/accounts:signInWithPassword" +
            $"?key={FirebaseSettings.ApiKey}";

        var request = new
        {
            email = email.Trim(),
            password,
            returnSecureToken = true
        };

        using HttpResponseMessage response =
            await _httpClient.PostAsJsonAsync(
                url,
                request,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(
                GetSignInErrorMessage(json));
        }

        FirebaseAuthResponse? authentication =
            JsonSerializer.Deserialize<FirebaseAuthResponse>(
                json);

        if (authentication is null
            || string.IsNullOrWhiteSpace(authentication.LocalId)
            || string.IsNullOrWhiteSpace(authentication.IdToken)
            || string.IsNullOrWhiteSpace(authentication.RefreshToken))
        {
            throw new InvalidOperationException(
                "Firebase devolvió una respuesta de autenticación inválida.");
        }

        return authentication;
    }

    public async Task<FirebaseRefreshTokenResponse>
        RefreshTokenAsync(
            string refreshToken,
            CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(refreshToken))
        {
            throw new ArgumentException(
                "No existe un token de actualización válido.");
        }

        string url =
            "https://securetoken.googleapis.com/v1/token" +
            $"?key={FirebaseSettings.ApiKey}";

        Dictionary<string, string> requestData =
            new()
            {
                ["grant_type"] = "refresh_token",
                ["refresh_token"] = refreshToken.Trim()
            };

        using FormUrlEncodedContent content =
            new(requestData);

        using HttpResponseMessage response =
            await _httpClient.PostAsync(
                url,
                content,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(
                GetRefreshTokenErrorMessage(json));
        }

        FirebaseRefreshTokenResponse? refreshResponse =
            JsonSerializer
                .Deserialize<FirebaseRefreshTokenResponse>(
                    json);

        if (refreshResponse is null
            || string.IsNullOrWhiteSpace(
                refreshResponse.UserId)
            || string.IsNullOrWhiteSpace(
                refreshResponse.IdToken)
            || string.IsNullOrWhiteSpace(
                refreshResponse.RefreshToken))
        {
            throw new InvalidOperationException(
                "Firebase devolvió una renovación de sesión inválida.");
        }

        return refreshResponse;
    }

    private static string GetSignInErrorMessage(
        string json)
    {
        string firebaseError =
            GetFirebaseErrorCode(json);

        return firebaseError switch
        {
            "EMAIL_NOT_FOUND" =>
                "No existe una cuenta con ese correo.",

            "INVALID_PASSWORD" =>
                "La contraseña es incorrecta.",

            "INVALID_LOGIN_CREDENTIALS" =>
                "El correo o la contraseña son incorrectos.",

            "USER_DISABLED" =>
                "Este usuario se encuentra deshabilitado.",

            "TOO_MANY_ATTEMPTS_TRY_LATER" =>
                "Se realizaron demasiados intentos. " +
                "Intenta nuevamente más tarde.",

            _ =>
                "No fue posible iniciar sesión."
        };
    }

    private static string GetRefreshTokenErrorMessage(
        string json)
    {
        string firebaseError =
            GetFirebaseErrorCode(json);

        return firebaseError switch
        {
            "TOKEN_EXPIRED" =>
                "La sesión expiró. Debes iniciar sesión nuevamente.",

            "INVALID_REFRESH_TOKEN" =>
                "La sesión guardada ya no es válida.",

            "MISSING_REFRESH_TOKEN" =>
                "No se encontró el token necesario para restaurar la sesión.",

            "USER_DISABLED" =>
                "Este usuario se encuentra deshabilitado.",

            "USER_NOT_FOUND" =>
                "El usuario de la sesión guardada ya no existe.",

            "PROJECT_NUMBER_MISMATCH" =>
                "La sesión guardada no pertenece a este proyecto de Firebase.",

            "INVALID_GRANT_TYPE" =>
                "Firebase rechazó el tipo de renovación solicitado.",

            _ =>
                "No fue posible restaurar la sesión guardada."
        };
    }

    private static string GetFirebaseErrorCode(
        string json)
    {
        try
        {
            using JsonDocument document =
                JsonDocument.Parse(json);

            if (!document.RootElement.TryGetProperty(
                    "error",
                    out JsonElement errorElement))
            {
                return string.Empty;
            }

            if (errorElement.ValueKind ==
                JsonValueKind.String)
            {
                return errorElement.GetString()
                    ?? string.Empty;
            }

            if (errorElement.TryGetProperty(
                    "message",
                    out JsonElement messageElement))
            {
                return messageElement.GetString()
                    ?? string.Empty;
            }

            return string.Empty;
        }
        catch
        {
            return string.Empty;
        }
    }
}