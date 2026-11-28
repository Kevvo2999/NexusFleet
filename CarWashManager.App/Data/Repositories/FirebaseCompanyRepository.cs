using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using CarWashManager.App.Core.Constants;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Data.Repositories;

public sealed class FirebaseCompanyRepository : ICompanyRepository
{
    private readonly HttpClient _httpClient;
    private readonly IUserSession _userSession;

    public FirebaseCompanyRepository(
        HttpClient httpClient,
        IUserSession userSession)
    {
        _httpClient = httpClient;
        _userSession = userSession;
    }

    public async Task<IReadOnlyList<Company>> GetAllAsync(
        CancellationToken cancellationToken = default)
    {
        EnsureAuthenticated();

        var companies = new List<Company>();
        string? pageToken = null;

        do
        {
            string url =
                $"{FirebaseSettings.FirestoreBaseUrl}/companies?pageSize=1000";

            if (!string.IsNullOrWhiteSpace(pageToken))
            {
                url +=
                    $"&pageToken={Uri.EscapeDataString(pageToken)}";
            }

            using HttpRequestMessage request =
                CreateAuthorizedRequest(HttpMethod.Get, url);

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
                "consultar las empresas");

            using JsonDocument document =
                JsonDocument.Parse(json);

            if (document.RootElement.TryGetProperty(
                    "documents",
                    out JsonElement documents))
            {
                foreach (JsonElement item in documents.EnumerateArray())
                {
                    companies.Add(ParseCompany(item));
                }
            }

            pageToken = document.RootElement.TryGetProperty(
                    "nextPageToken",
                    out JsonElement tokenElement)
                ? tokenElement.GetString()
                : null;
        }
        while (!string.IsNullOrWhiteSpace(pageToken));

        return companies
            .OrderBy(company => company.Name)
            .ToList();
    }

    public async Task<IReadOnlyList<Company>> GetActiveAsync(
        CancellationToken cancellationToken = default)
    {
        IReadOnlyList<Company> companies =
            await GetAllAsync(cancellationToken);

        return companies
            .Where(company => company.IsActive)
            .OrderBy(company => company.Name)
            .ToList();
    }

    public async Task<Company?> GetByIdAsync(
        string id,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(id);
        EnsureAuthenticated();

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/companies/" +
            Uri.EscapeDataString(id);

        using HttpRequestMessage request =
            CreateAuthorizedRequest(HttpMethod.Get, url);

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        string json =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        if (response.StatusCode == HttpStatusCode.NotFound)
            return null;

        EnsureSuccess(
            response,
            json,
            "consultar la empresa");

        using JsonDocument document =
            JsonDocument.Parse(json);

        return ParseCompany(document.RootElement);
    }

    public async Task<Company> AddAsync(
        Company company,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(company);
        EnsureAuthenticated();

        if (string.IsNullOrWhiteSpace(company.Name))
        {
            throw new ArgumentException(
                "El nombre de la empresa es obligatorio.");
        }

        company.Name = company.Name.Trim();
        company.CreatedAt = DateTime.UtcNow;
        company.CreatedByUserId = _userSession.UserId;

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/companies";

        object body = CreateDocumentBody(company);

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
            "registrar la empresa");

        using JsonDocument document =
            JsonDocument.Parse(json);

        return ParseCompany(document.RootElement);
    }

    public async Task UpdateAsync(
        Company company,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(company);
        ArgumentException.ThrowIfNullOrWhiteSpace(company.Id);
        EnsureAuthenticated();

        if (string.IsNullOrWhiteSpace(company.Name))
        {
            throw new ArgumentException(
                "El nombre de la empresa es obligatorio.");
        }

        company.Name = company.Name.Trim();

        string url =
            $"{FirebaseSettings.FirestoreBaseUrl}/companies/" +
            $"{Uri.EscapeDataString(company.Id)}" +
            "?currentDocument.exists=true";

        object body = CreateDocumentBody(company);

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
            "actualizar la empresa");
    }

    private HttpRequestMessage CreateAuthorizedRequest(
        HttpMethod method,
        string url,
        HttpContent? content = null)
    {
        EnsureAuthenticated();

        var request = new HttpRequestMessage(method, url);

        request.Headers.Authorization =
            new AuthenticationHeaderValue(
                "Bearer",
                _userSession.IdToken);

        request.Content = content;

        return request;
    }

    private static object CreateDocumentBody(Company company)
    {
        return new
        {
            fields = new
            {
                name = new
                {
                    stringValue = company.Name
                },
                isActive = new
                {
                    booleanValue = company.IsActive
                },
                createdAt = new
                {
                    timestampValue = FormatTimestamp(
                        company.CreatedAt)
                },
                createdByUserId = new
                {
                    stringValue = company.CreatedByUserId
                }
            }
        };
    }

    private static Company ParseCompany(JsonElement document)
    {
        JsonElement fields =
            document.GetProperty("fields");

        string documentName =
            document.TryGetProperty(
                "name",
                out JsonElement nameElement)
                ? nameElement.GetString() ?? string.Empty
                : string.Empty;

        return new Company
        {
            Id = ExtractDocumentId(documentName),
            Name = GetString(fields, "name"),
            IsActive = GetBoolean(fields, "isActive"),
            CreatedAt = GetTimestamp(fields, "createdAt"),
            CreatedByUserId =
                GetString(fields, "createdByUserId")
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

        string? timestamp = value.GetString();

        return DateTime.TryParse(
            timestamp,
            CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal |
            DateTimeStyles.AdjustToUniversal,
            out DateTime result)
                ? result
                : DateTime.MinValue;
    }

    private static string FormatTimestamp(DateTime dateTime)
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
        if (string.IsNullOrWhiteSpace(documentName))
            return string.Empty;

        int lastSlash = documentName.LastIndexOf('/');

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
            return;

        if (response.StatusCode is
            HttpStatusCode.Unauthorized or
            HttpStatusCode.Forbidden)
        {
            throw new InvalidOperationException(
                "No tienes autorización para realizar esta operación.");
        }

        string details = GetFirebaseError(json);

        throw new InvalidOperationException(
            $"No fue posible {action}. {details}");
    }

    private static string GetFirebaseError(string json)
    {
        try
        {
            using JsonDocument document =
                JsonDocument.Parse(json);

            return document.RootElement
                .GetProperty("error")
                .GetProperty("message")
                .GetString() ?? string.Empty;
        }
        catch
        {
            return string.Empty;
        }
    }
}