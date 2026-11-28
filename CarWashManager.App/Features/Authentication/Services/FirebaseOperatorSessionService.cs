using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using CarWashManager.App.Core.Constants;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Features.Authentication.Models;

namespace CarWashManager.App.Features.Authentication.Services;

public sealed class FirebaseOperatorSessionService
    : IOperatorSessionService
{
    private const string CollectionName =
        "systemStatus";

    private const string DocumentId =
        "operatorSession";

    private const string OperatorRole =
        "operator";

    private readonly HttpClient _httpClient;
    private readonly IUserSession _userSession;

    public FirebaseOperatorSessionService(
        HttpClient httpClient,
        IUserSession userSession)
    {
        _httpClient =
            httpClient;

        _userSession =
            userSession;
    }

    public async Task RecordCurrentSessionAsync(
        CancellationToken cancellationToken = default)
    {
        EnsureAuthenticated();

        string currentRole =
            _userSession.Profile?.Role?.Trim()
            ?? string.Empty;

        /*
         * El servicio solo debe registrar accesos de la
         * cuenta operativa compartida.
         */
        if (!currentRole.Equals(
                OperatorRole,
                StringComparison.OrdinalIgnoreCase))
        {
            return;
        }

        string operatorName =
            _userSession.Profile?.FullName?.Trim()
            ?? string.Empty;

        if (string.IsNullOrWhiteSpace(
                operatorName))
        {
            operatorName =
                "Cuenta operativa";
        }

        /*
         * El commit utiliza REQUEST_TIME para que startedAt
         * sea generado por Firestore y no por el reloj del
         * celular.
         */
        var requestBody = new
        {
            writes = new object[]
            {
                new
                {
                    update = new
                    {
                        name =
                            GetDocumentName(),

                        fields =
                            CreateFirestoreFields(
                                _userSession.UserId,
                                operatorName)
                    },

                    updateTransforms = new[]
                    {
                        new
                        {
                            fieldPath =
                                "startedAt",

                            setToServerValue =
                                "REQUEST_TIME"
                        }
                    }
                }
            }
        };

        string json =
            JsonSerializer.Serialize(
                requestBody);

        using HttpRequestMessage request =
            CreateRequest(
                HttpMethod.Post,
                $"{FirebaseSettings.FirestoreBaseUrl}:commit");

        request.Content =
            new StringContent(
                json,
                Encoding.UTF8,
                "application/json");

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        string responseBody =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        EnsureSuccessfulResponse(
            response,
            responseBody,
            "No se pudo registrar el inicio de la sesión operativa.");
    }

    public async Task<OperatorSessionInfo?> GetLatestAsync(
        CancellationToken cancellationToken = default)
    {
        EnsureAuthenticated();

        using HttpRequestMessage request =
            CreateRequest(
                HttpMethod.Get,
                $"{FirebaseSettings.FirestoreBaseUrl}/" +
                $"{CollectionName}/{DocumentId}");

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        if (response.StatusCode ==
            HttpStatusCode.NotFound)
        {
            return null;
        }

        string responseBody =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        EnsureSuccessfulResponse(
            response,
            responseBody,
            "No se pudo consultar la actividad de la cuenta operativa.");

        using JsonDocument document =
            JsonDocument.Parse(
                responseBody);

        if (!document.RootElement.TryGetProperty(
                "fields",
                out JsonElement fields))
        {
            return null;
        }

        DateTimeOffset? startedAt =
            GetTimestampField(
                fields,
                "startedAt");

        if (!startedAt.HasValue)
        {
            return null;
        }

        return new OperatorSessionInfo
        {
            OperatorUserId =
                GetStringField(
                    fields,
                    "operatorUserId"),

            OperatorNameSnapshot =
                GetStringField(
                    fields,
                    "operatorNameSnapshot"),

            StartedAt =
                startedAt.Value
        };
    }

    private HttpRequestMessage CreateRequest(
        HttpMethod method,
        string url)
    {
        var request =
            new HttpRequestMessage(
                method,
                url);

        request.Headers.Authorization =
            new AuthenticationHeaderValue(
                "Bearer",
                _userSession.IdToken);

        return request;
    }

    private static Dictionary<string, object>
        CreateFirestoreFields(
            string operatorUserId,
            string operatorNameSnapshot)
    {
        return new Dictionary<string, object>
        {
            ["operatorUserId"] = new
            {
                stringValue =
                    operatorUserId
            },

            ["operatorNameSnapshot"] = new
            {
                stringValue =
                    operatorNameSnapshot
            }
        };
    }

    private static string GetDocumentName()
    {
        return
            $"projects/{FirebaseSettings.ProjectId}/" +
            "databases/(default)/documents/" +
            $"{CollectionName}/{DocumentId}";
    }

    private static string GetStringField(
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

        return value.GetString()
            ?? string.Empty;
    }

    private static DateTimeOffset? GetTimestampField(
        JsonElement fields,
        string fieldName)
    {
        if (!fields.TryGetProperty(
                fieldName,
                out JsonElement field))
        {
            return null;
        }

        if (!field.TryGetProperty(
                "timestampValue",
                out JsonElement value))
        {
            return null;
        }

        string? timestamp =
            value.GetString();

        if (DateTimeOffset.TryParse(
                timestamp,
                CultureInfo.InvariantCulture,
                DateTimeStyles.RoundtripKind,
                out DateTimeOffset parsedTimestamp))
        {
            return parsedTimestamp;
        }

        return null;
    }

    private static void EnsureSuccessfulResponse(
        HttpResponseMessage response,
        string responseBody,
        string defaultMessage)
    {
        if (response.IsSuccessStatusCode)
        {
            return;
        }

        string errorMessage =
            defaultMessage;

        try
        {
            using JsonDocument document =
                JsonDocument.Parse(
                    responseBody);

            if (document.RootElement.TryGetProperty(
                    "error",
                    out JsonElement error)
                && error.TryGetProperty(
                    "message",
                    out JsonElement message))
            {
                string? firebaseMessage =
                    message.GetString();

                if (!string.IsNullOrWhiteSpace(
                        firebaseMessage))
                {
                    errorMessage =
                        $"{defaultMessage} {firebaseMessage}";
                }
            }
        }
        catch (JsonException)
        {
            // Se conserva el mensaje general.
        }

        throw new InvalidOperationException(
            errorMessage);
    }

    private void EnsureAuthenticated()
    {
        if (!_userSession.IsAuthenticated)
        {
            throw new InvalidOperationException(
                "La sesión del usuario no está activa.");
        }
    }
}