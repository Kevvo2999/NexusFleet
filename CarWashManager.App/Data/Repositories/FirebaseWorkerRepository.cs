using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using CarWashManager.App.Core.Constants;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Data.Repositories;

public sealed class FirebaseWorkerRepository : IWorkerRepository
{
    private readonly HttpClient _httpClient;
    private readonly IUserSession _userSession;

    public FirebaseWorkerRepository(
        HttpClient httpClient,
        IUserSession userSession)
    {
        _httpClient = httpClient;
        _userSession = userSession;
    }

    public async Task<IReadOnlyList<Worker>> GetAllAsync(
        CancellationToken cancellationToken = default)
    {
        EnsureAuthenticated();

        var workers = new List<Worker>();
        string? pageToken = null;

        do
        {
            string url =
                $"{FirebaseSettings.FirestoreBaseUrl}/workers?pageSize=1000";

            if (!string.IsNullOrWhiteSpace(pageToken))
            {
                url +=
                    $"&pageToken={Uri.EscapeDataString(pageToken)}";
            }

            using HttpRequestMessage request =
                CreateAuthorizedRequest(
                    HttpMethod.Get,
                    url);

            using HttpResponseMessage response =
                await _httpClient.SendAsync(
                    request,
                    cancellationToken);

            string json =
                await response.Content.ReadAsStringAsync(
                    cancellationToken);

            EnsureSuccess(
                response,
                json,
                "consultar los trabajadores");

            using JsonDocument document =
                JsonDocument.Parse(json);

            if (document.RootElement.TryGetProperty(
                    "documents",
                    out JsonElement documents))
            {
                foreach (JsonElement item
                         in documents.EnumerateArray())
                {
                    workers.Add(
                        ParseWorker(item));
                }
            }

            pageToken =
                document.RootElement.TryGetProperty(
                    "nextPageToken",
                    out JsonElement tokenElement)
                    ? tokenElement.GetString()
                    : null;
        }
        while (!string.IsNullOrWhiteSpace(pageToken));

        return workers
            .OrderBy(worker => worker.FullName)
            .ToList();
    }

    public async Task<IReadOnlyList<Worker>> GetActiveAsync(
        CancellationToken cancellationToken = default)
    {
        IReadOnlyList<Worker> workers =
            await GetAllAsync(cancellationToken);

        return workers
            .Where(worker => worker.IsActive)
            .OrderBy(worker => worker.FullName)
            .ToList();
    }

    public async Task<Worker?> GetByIdAsync(
        string workerId,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(
            workerId);

        EnsureAuthenticated();

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/workers/" +
            Uri.EscapeDataString(workerId);

        using HttpRequestMessage request =
            CreateAuthorizedRequest(
                HttpMethod.Get,
                url);

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        if (response.StatusCode ==
            HttpStatusCode.NotFound)
        {
            return null;
        }

        EnsureSuccess(
            response,
            json,
            "consultar el trabajador");

        using JsonDocument document =
            JsonDocument.Parse(json);

        return ParseWorker(
            document.RootElement);
    }

    public async Task<Worker> AddAsync(
        Worker worker,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(worker);

        EnsureAuthenticated();

        if (string.IsNullOrWhiteSpace(
                worker.FullName))
        {
            throw new ArgumentException(
                "El nombre del trabajador es obligatorio.");
        }

        worker.FullName =
            worker.FullName.Trim();

        worker.IsActive = true;
        worker.CreatedAt = DateTime.UtcNow;
        worker.CreatedByUserId =
            _userSession.UserId;

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/workers";

        object body =
            CreateDocumentBody(worker);

        using HttpRequestMessage request =
            CreateAuthorizedRequest(
                HttpMethod.Post,
                url,
                JsonContent.Create(body));

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        EnsureSuccess(
            response,
            json,
            "registrar el trabajador");

        using JsonDocument document =
            JsonDocument.Parse(json);

        return ParseWorker(
            document.RootElement);
    }

    public async Task UpdateAsync(
        Worker worker,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(worker);

        ArgumentException.ThrowIfNullOrWhiteSpace(
            worker.Id);

        EnsureAuthenticated();

        if (string.IsNullOrWhiteSpace(
                worker.FullName))
        {
            throw new ArgumentException(
                "El nombre del trabajador es obligatorio.");
        }

        worker.FullName =
            worker.FullName.Trim();

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/workers/" +
            $"{Uri.EscapeDataString(worker.Id)}" +
            "?currentDocument.exists=true";

        object body =
            CreateDocumentBody(worker);

        using HttpRequestMessage request =
            CreateAuthorizedRequest(
                HttpMethod.Patch,
                url,
                JsonContent.Create(body));

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        EnsureSuccess(
            response,
            json,
            "actualizar el trabajador");
    }

    public async Task SetActiveAsync(
        string workerId,
        bool isActive,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(
            workerId);

        EnsureAuthenticated();

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/workers/" +
            $"{Uri.EscapeDataString(workerId)}" +
            "?updateMask.fieldPaths=isActive" +
            "&currentDocument.exists=true";

        object body = new
        {
            fields = new
            {
                isActive = new
                {
                    booleanValue = isActive
                }
            }
        };

        using HttpRequestMessage request =
            CreateAuthorizedRequest(
                HttpMethod.Patch,
                url,
                JsonContent.Create(body));

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        string action =
            isActive
                ? "reactivar el trabajador"
                : "dar de baja al trabajador";

        EnsureSuccess(
            response,
            json,
            action);
    }

    private HttpRequestMessage CreateAuthorizedRequest(
        HttpMethod method,
        string url,
        HttpContent? content = null)
    {
        EnsureAuthenticated();

        var request =
            new HttpRequestMessage(
                method,
                url);

        request.Headers.Authorization =
            new AuthenticationHeaderValue(
                "Bearer",
                _userSession.IdToken);

        request.Content = content;

        return request;
    }

    private static object CreateDocumentBody(
        Worker worker)
    {
        return new
        {
            fields = new
            {
                fullName = new
                {
                    stringValue =
                        worker.FullName
                },
                isActive = new
                {
                    booleanValue =
                        worker.IsActive
                },
                createdAt = new
                {
                    timestampValue =
                        FormatTimestamp(
                            worker.CreatedAt)
                },
                createdByUserId = new
                {
                    stringValue =
                        worker.CreatedByUserId
                }
            }
        };
    }

    private static Worker ParseWorker(
        JsonElement document)
    {
        JsonElement fields =
            document.GetProperty("fields");

        string documentName =
            document.TryGetProperty(
                "name",
                out JsonElement nameElement)
                ? nameElement.GetString()
                    ?? string.Empty
                : string.Empty;

        return new Worker
        {
            Id =
                ExtractDocumentId(
                    documentName),

            FullName =
                GetString(
                    fields,
                    "fullName"),

            IsActive =
                GetBoolean(
                    fields,
                    "isActive"),

            CreatedAt =
                GetTimestamp(
                    fields,
                    "createdAt"),

            CreatedByUserId =
                GetString(
                    fields,
                    "createdByUserId")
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

        return value.GetString()
            ?? string.Empty;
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

    private static DateTime GetTimestamp(
        JsonElement fields,
        string fieldName)
    {
        if (!fields.TryGetProperty(
                fieldName,
                out JsonElement field))
        {
            return DateTime.MinValue;
        }

        if (!field.TryGetProperty(
                "timestampValue",
                out JsonElement value))
        {
            return DateTime.MinValue;
        }

        string? timestamp =
            value.GetString();

        return DateTime.TryParse(
            timestamp,
            CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal |
            DateTimeStyles.AdjustToUniversal,
            out DateTime result)
                ? result
                : DateTime.MinValue;
    }

    private static string FormatTimestamp(
        DateTime dateTime)
    {
        return dateTime
            .ToUniversalTime()
            .ToString(
                "yyyy-MM-dd'T'HH:mm:ss.fff'Z'",
                CultureInfo.InvariantCulture);
    }

    private static string ExtractDocumentId(
        string documentName)
    {
        if (string.IsNullOrWhiteSpace(
                documentName))
        {
            return string.Empty;
        }

        int lastSlash =
            documentName.LastIndexOf('/');

        return lastSlash >= 0
            ? documentName[(lastSlash + 1)..]
            : documentName;
    }

    private void EnsureAuthenticated()
    {
        if (!_userSession.IsAuthenticated)
        {
            throw new InvalidOperationException(
                "No existe una sesión de usuario activa.");
        }
    }

    private static void EnsureSuccess(
        HttpResponseMessage response,
        string json,
        string action)
    {
        if (response.IsSuccessStatusCode)
        {
            return;
        }

        if (response.StatusCode is
            HttpStatusCode.Unauthorized or
            HttpStatusCode.Forbidden)
        {
            throw new InvalidOperationException(
                "No tienes autorización para realizar esta operación.");
        }

        string details =
            GetFirebaseError(json);

        throw new InvalidOperationException(
            $"No fue posible {action}. {details}");
    }

    private static string GetFirebaseError(
        string json)
    {
        try
        {
            using JsonDocument document =
                JsonDocument.Parse(json);

            return document.RootElement
                .GetProperty("error")
                .GetProperty("message")
                .GetString()
                ?? string.Empty;
        }
        catch
        {
            return string.Empty;
        }
    }
}