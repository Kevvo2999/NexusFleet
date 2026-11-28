using System.Globalization;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using CarWashManager.App.Core.Constants;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;

namespace CarWashManager.App.Data.Repositories;

public sealed class FirebaseWorkRecordRepository
    : IWorkRecordRepository
{
    private const string CollectionName =
        "workRecords";

    private const string ActiveVehiclesCollectionName =
        "activeVehicles";

    private const int MaximumSignatureSizeBytes =
        307200;

    private readonly HttpClient _httpClient;
    private readonly IUserSession _userSession;

    public FirebaseWorkRecordRepository(
        HttpClient httpClient,
        IUserSession userSession)
    {
        _httpClient = httpClient;
        _userSession = userSession;
    }

    public async Task<IReadOnlyList<WorkRecord>>
        GetByCompanyAsync(
            string companyId,
            CancellationToken cancellationToken = default)
    {
        EnsureAuthenticated();

        if (string.IsNullOrWhiteSpace(companyId))
        {
            throw new ArgumentException(
                "El identificador de la empresa es obligatorio.",
                nameof(companyId));
        }

        var requestBody = new
        {
            structuredQuery = new
            {
                @from = new[]
                {
                    new
                    {
                        collectionId = CollectionName
                    }
                },

                where = new
                {
                    fieldFilter = new
                    {
                        field = new
                        {
                            fieldPath = "companyId"
                        },

                        op = "EQUAL",

                        value = new
                        {
                            stringValue = companyId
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
                $"{FirebaseSettings.FirestoreBaseUrl}:runQuery");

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
            responseBody);

        using JsonDocument document =
            JsonDocument.Parse(
                responseBody);

        var records =
            new List<WorkRecord>();

        foreach (JsonElement result
                 in document.RootElement.EnumerateArray())
        {
            if (!result.TryGetProperty(
                    "document",
                    out JsonElement firestoreDocument))
            {
                continue;
            }

            records.Add(
                ParseDocument(
                    firestoreDocument));
        }

        return records
            .OrderByDescending(
                record =>
                    record.ServiceDate)
            .ThenByDescending(
                record =>
                    record.CreatedAt)
            .ToList();
    }

    public async Task<IReadOnlyList<WorkRecord>>
        GetByCompanyAndDateRangeAsync(
            string companyId,
            DateTime startDate,
            DateTime endDate,
            CancellationToken cancellationToken = default)
    {
        if (endDate.Date < startDate.Date)
        {
            throw new ArgumentException(
                "La fecha final no puede ser anterior a la fecha inicial.");
        }

        IReadOnlyList<WorkRecord> companyRecords =
            await GetByCompanyAsync(
                companyId,
                cancellationToken);

        DateTime normalizedStartDate =
            startDate.Date;

        DateTime normalizedEndDate =
            endDate.Date;

        return companyRecords
            .Where(record =>
                record.ServiceDate.Date >= normalizedStartDate
                && record.ServiceDate.Date <= normalizedEndDate)
            .OrderBy(
                record =>
                    record.ServiceDate)
            .ThenBy(
                record =>
                    record.CreatedAt)
            .ToList();
    }

    public async Task<WorkRecord?> GetByIdAsync(
        string id,
        CancellationToken cancellationToken = default)
    {
        EnsureAuthenticated();

        if (string.IsNullOrWhiteSpace(id))
        {
            return null;
        }

        using HttpRequestMessage request =
            CreateRequest(
                HttpMethod.Get,
                $"{FirebaseSettings.FirestoreBaseUrl}/" +
                $"{CollectionName}/{id}");

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        if (response.StatusCode ==
            System.Net.HttpStatusCode.NotFound)
        {
            return null;
        }

        string responseBody =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        EnsureSuccessfulResponse(
            response,
            responseBody);

        using JsonDocument document =
            JsonDocument.Parse(
                responseBody);

        return ParseDocument(
            document.RootElement);
    }

    public async Task<WorkRecord> AddAsync(
        WorkRecord workRecord,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(
            workRecord);

        EnsureAuthenticated();

        ClearAdministrativeCorrection(
            workRecord);

        NormalizeWorkRecord(
            workRecord);

        workRecord.RegisteredByUserId =
            _userSession.UserId;

        workRecord.RegisteredByNameSnapshot =
            _userSession.Profile?.FullName?.Trim()
            ?? string.Empty;

        workRecord.CreatedAt =
            DateTime.UtcNow;

        workRecord.UpdatedAt =
            null;

        workRecord.UpdatedByUserId =
            string.Empty;

        ValidateWorkRecord(
            workRecord);

        Task<ActiveVehicleLock?> activeLockTask =
            GetActiveVehicleLockAsync(
                workRecord.LicensePlateKey,
                cancellationToken);

        Task<WorkRecord?> pendingRecordTask =
            FindPendingByLicensePlateKeyAsync(
                workRecord.LicensePlateKey,
                excludedRecordId: null,
                cancellationToken:
                    cancellationToken);

        await Task.WhenAll(
            activeLockTask,
            pendingRecordTask);

        ActiveVehicleLock? activeLock =
            await activeLockTask;

        WorkRecord? pendingRecord =
            await pendingRecordTask;

        if (activeLock is not null
            || pendingRecord is not null)
        {
            ThrowLicensePlateUnavailable(
                workRecord.LicensePlate);
        }

        workRecord.Id =
            Guid.NewGuid()
                .ToString("N");

        var writes =
            new List<object>
            {
                CreateWorkRecordWrite(
                    workRecord,
                    documentMustExist: false),

                CreateActiveVehicleWrite(
                    workRecord)
            };

        await CommitWritesAsync(
            writes,
            workRecord.LicensePlate,
            containsNewActiveVehicleLock: true,
            cancellationToken:
                cancellationToken);

        return workRecord;
    }

    public async Task UpdateAsync(
        WorkRecord workRecord,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(
            workRecord);

        EnsureAuthenticated();

        NormalizeWorkRecord(
            workRecord);

        if (string.IsNullOrWhiteSpace(
                workRecord.Id))
        {
            throw new ArgumentException(
                "El registro no tiene un identificador válido.",
                nameof(workRecord));
        }

        WorkRecord? storedRecord =
            await GetByIdAsync(
                workRecord.Id,
                cancellationToken);

        if (storedRecord is null)
        {
            throw new InvalidOperationException(
                "El registro ya no existe.");
        }

        DateTime updateDate =
            DateTime.UtcNow;

        workRecord.UpdatedAt =
            updateDate;

        workRecord.UpdatedByUserId =
            _userSession.UserId;

        if (workRecord.Status ==
                WorkRecord.DeliveredStatus
            && !string.IsNullOrWhiteSpace(
                workRecord.CorrectionReason))
        {
            workRecord.CorrectedAt =
                updateDate;

            workRecord.CorrectedByUserId =
                _userSession.UserId;

            workRecord.CorrectedByNameSnapshot =
                _userSession.Profile?.FullName?.Trim()
                ?? string.Empty;
        }

        ValidateWorkRecord(
            workRecord);

        var writes =
            new List<object>
            {
                CreateWorkRecordWrite(
                    workRecord,
                    documentMustExist: true)
            };

        bool createsActiveVehicleLock =
            false;

        bool isPendingCorrection =
            storedRecord.Status ==
                WorkRecord.PendingDeliveryStatus
            && workRecord.Status ==
                WorkRecord.PendingDeliveryStatus;

        bool isDeliveryCompletion =
            storedRecord.Status ==
                WorkRecord.PendingDeliveryStatus
            && workRecord.Status ==
                WorkRecord.DeliveredStatus;

        if (isPendingCorrection)
        {
            createsActiveVehicleLock =
                await PreparePendingCorrectionWritesAsync(
                    storedRecord,
                    workRecord,
                    writes,
                    cancellationToken);
        }
        else if (isDeliveryCompletion)
        {
            await PrepareDeliveryCompletionWritesAsync(
                storedRecord,
                writes,
                cancellationToken);
        }

        await CommitWritesAsync(
            writes,
            workRecord.LicensePlate,
            createsActiveVehicleLock,
            cancellationToken);
    }

    private async Task<bool>
        PreparePendingCorrectionWritesAsync(
            WorkRecord storedRecord,
            WorkRecord updatedRecord,
            List<object> writes,
            CancellationToken cancellationToken)
    {
        string previousPlateKey =
            storedRecord.LicensePlateKey;

        string updatedPlateKey =
            updatedRecord.LicensePlateKey;

        Task<ActiveVehicleLock?> updatedLockTask =
            GetActiveVehicleLockAsync(
                updatedPlateKey,
                cancellationToken);

        Task<WorkRecord?> duplicateRecordTask =
            FindPendingByLicensePlateKeyAsync(
                updatedPlateKey,
                updatedRecord.Id,
                cancellationToken);

        Task<ActiveVehicleLock?> previousLockTask =
            previousPlateKey == updatedPlateKey
                ? updatedLockTask
                : GetActiveVehicleLockAsync(
                    previousPlateKey,
                    cancellationToken);

        await Task.WhenAll(
            updatedLockTask,
            duplicateRecordTask,
            previousLockTask);

        ActiveVehicleLock? updatedLock =
            await updatedLockTask;

        WorkRecord? duplicateRecord =
            await duplicateRecordTask;

        ActiveVehicleLock? previousLock =
            await previousLockTask;

        if (duplicateRecord is not null
            || (updatedLock is not null
                && updatedLock.WorkRecordId !=
                    updatedRecord.Id))
        {
            ThrowLicensePlateUnavailable(
                updatedRecord.LicensePlate);
        }

        bool createsUpdatedLock =
            updatedLock is null;

        if (createsUpdatedLock)
        {
            writes.Add(
                CreateActiveVehicleWrite(
                    updatedRecord));
        }

        if (previousPlateKey != updatedPlateKey
            && previousLock?.WorkRecordId ==
                updatedRecord.Id)
        {
            writes.Add(
                CreateDeleteActiveVehicleWrite(
                    previousPlateKey));
        }

        return createsUpdatedLock;
    }

    private async Task
        PrepareDeliveryCompletionWritesAsync(
            WorkRecord storedRecord,
            List<object> writes,
            CancellationToken cancellationToken)
    {
        ActiveVehicleLock? activeLock =
            await GetActiveVehicleLockAsync(
                storedRecord.LicensePlateKey,
                cancellationToken);

        if (activeLock is null)
        {
            return;
        }

        if (activeLock.WorkRecordId !=
            storedRecord.Id)
        {
            throw new InvalidOperationException(
                "La matrícula está vinculada a otro registro pendiente. " +
                "Actualiza la lista antes de continuar.");
        }

        writes.Add(
            CreateDeleteActiveVehicleWrite(
                storedRecord.LicensePlateKey));
    }

    private async Task<ActiveVehicleLock?>
        GetActiveVehicleLockAsync(
            string licensePlateKey,
            CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(
                licensePlateKey))
        {
            return null;
        }

        using HttpRequestMessage request =
            CreateRequest(
                HttpMethod.Get,
                $"{FirebaseSettings.FirestoreBaseUrl}/" +
                $"{ActiveVehiclesCollectionName}/" +
                Uri.EscapeDataString(
                    licensePlateKey));

        using HttpResponseMessage response =
            await _httpClient.SendAsync(
                request,
                cancellationToken);

        if (response.StatusCode ==
            System.Net.HttpStatusCode.NotFound)
        {
            return null;
        }

        string responseBody =
            await response.Content.ReadAsStringAsync(
                cancellationToken);

        EnsureSuccessfulResponse(
            response,
            responseBody);

        using JsonDocument document =
            JsonDocument.Parse(
                responseBody);

        JsonElement fields =
            document.RootElement
                .GetProperty("fields");

        return new ActiveVehicleLock(
            GetStringField(
                fields,
                "workRecordId"));
    }

    private async Task<WorkRecord?>
        FindPendingByLicensePlateKeyAsync(
            string licensePlateKey,
            string? excludedRecordId,
            CancellationToken cancellationToken)
    {
        var requestBody = new
        {
            structuredQuery = new
            {
                @from = new[]
                {
                    new
                    {
                        collectionId =
                            CollectionName
                    }
                },

                where = new
                {
                    fieldFilter = new
                    {
                        field = new
                        {
                            fieldPath =
                                "status"
                        },

                        op =
                            "EQUAL",

                        value = new
                        {
                            stringValue =
                                WorkRecord
                                    .PendingDeliveryStatus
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
                $"{FirebaseSettings.FirestoreBaseUrl}:runQuery");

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
            responseBody);

        using JsonDocument document =
            JsonDocument.Parse(
                responseBody);

        foreach (JsonElement result
                 in document.RootElement.EnumerateArray())
        {
            if (!result.TryGetProperty(
                    "document",
                    out JsonElement firestoreDocument))
            {
                continue;
            }

            WorkRecord pendingRecord =
                ParseDocument(
                    firestoreDocument);

            if (pendingRecord.Id ==
                excludedRecordId)
            {
                continue;
            }

            if (pendingRecord.LicensePlateKey ==
                licensePlateKey)
            {
                return pendingRecord;
            }
        }

        return null;
    }

    private async Task CommitWritesAsync(
        IReadOnlyList<object> writes,
        string licensePlate,
        bool containsNewActiveVehicleLock,
        CancellationToken cancellationToken)
    {
        var requestBody = new
        {
            writes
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

        if (!response.IsSuccessStatusCode
            && containsNewActiveVehicleLock
            && IsWriteConflict(
                response,
                responseBody))
        {
            ThrowLicensePlateUnavailable(
                licensePlate);
        }

        EnsureSuccessfulResponse(
            response,
            responseBody);
    }

    private static object CreateWorkRecordWrite(
        WorkRecord workRecord,
        bool documentMustExist)
    {
        return new
        {
            update = new
            {
                name =
                    GetDocumentName(
                        CollectionName,
                        workRecord.Id),

                fields =
                    CreateFirestoreFields(
                        workRecord)
            },

            currentDocument = new
            {
                exists =
                    documentMustExist
            }
        };
    }

    private static object CreateActiveVehicleWrite(
        WorkRecord workRecord)
    {
        return new
        {
            update = new
            {
                name =
                    GetDocumentName(
                        ActiveVehiclesCollectionName,
                        workRecord.LicensePlateKey),

                fields =
                    CreateActiveVehicleFields(
                        workRecord)
            },

            currentDocument = new
            {
                exists =
                    false
            }
        };
    }

    private static object
        CreateDeleteActiveVehicleWrite(
            string licensePlateKey)
    {
        return new
        {
            delete =
                GetDocumentName(
                    ActiveVehiclesCollectionName,
                    licensePlateKey),

            currentDocument = new
            {
                exists =
                    true
            }
        };
    }

    private static Dictionary<string, object>
        CreateActiveVehicleFields(
            WorkRecord workRecord)
    {
        return new Dictionary<string, object>
        {
            ["workRecordId"] = new
            {
                stringValue =
                    workRecord.Id
            },

            ["licensePlateKey"] = new
            {
                stringValue =
                    workRecord.LicensePlateKey
            },

            ["licensePlate"] = new
            {
                stringValue =
                    workRecord.LicensePlate
            }
        };
    }

    private static string GetDocumentName(
        string collectionName,
        string documentId)
    {
        return
            $"projects/{FirebaseSettings.ProjectId}/" +
            "databases/(default)/documents/" +
            $"{collectionName}/{documentId}";
    }

    private static void NormalizeWorkRecord(
        WorkRecord workRecord)
    {
        workRecord.CompanyId =
            (workRecord.CompanyId
             ?? string.Empty)
            .Trim();

        workRecord.CompanyNameSnapshot =
            (workRecord.CompanyNameSnapshot
             ?? string.Empty)
            .Trim();

        workRecord.LicensePlate =
            (workRecord.LicensePlate
             ?? string.Empty)
            .Trim()
            .ToUpperInvariant();

        workRecord.LicensePlateKey =
            CreateLicensePlateKey(
                workRecord.LicensePlate);

        workRecord.VehicleModel =
            (workRecord.VehicleModel
             ?? string.Empty)
            .Trim();

        workRecord.VehicleColor =
            (workRecord.VehicleColor
             ?? string.Empty)
            .Trim();

        workRecord.Service =
            (workRecord.Service
             ?? string.Empty)
            .Trim();

        workRecord.WorkerId =
            (workRecord.WorkerId
             ?? string.Empty)
            .Trim();

        workRecord.WorkerNameSnapshot =
            (workRecord.WorkerNameSnapshot
             ?? string.Empty)
            .Trim();

        workRecord.SignedByName =
            (workRecord.SignedByName
             ?? string.Empty)
            .Trim();

        workRecord.SignerType =
            (workRecord.SignerType
             ?? string.Empty)
            .Trim();

        workRecord.SignatureImageBase64 =
            (workRecord.SignatureImageBase64
             ?? string.Empty)
            .Trim();

        workRecord.SignatureContentType =
            string.IsNullOrWhiteSpace(
                workRecord.SignatureContentType)
                ? "image/png"
                : workRecord
                    .SignatureContentType
                    .Trim();

        workRecord.RegisteredByUserId =
            (workRecord.RegisteredByUserId
             ?? string.Empty)
            .Trim();

        workRecord.RegisteredByNameSnapshot =
            (workRecord.RegisteredByNameSnapshot
             ?? string.Empty)
            .Trim();

        workRecord.UpdatedByUserId =
            (workRecord.UpdatedByUserId
             ?? string.Empty)
            .Trim();

        workRecord.CorrectionReason =
            (workRecord.CorrectionReason
             ?? string.Empty)
            .Trim();

        workRecord.CorrectedByUserId =
            (workRecord.CorrectedByUserId
             ?? string.Empty)
            .Trim();

        workRecord.CorrectedByNameSnapshot =
            (workRecord.CorrectedByNameSnapshot
             ?? string.Empty)
            .Trim();

        workRecord.Status =
            ResolveStatus(
                workRecord);

        if (workRecord.Status ==
            WorkRecord.DeliveredStatus)
        {
            workRecord.SignedAt ??=
                workRecord.DeliveredAt
                ?? DateTime.UtcNow;

            workRecord.DeliveredAt ??=
                workRecord.SignedAt;
        }
        else
        {
            workRecord.SignedByName =
                string.Empty;

            workRecord.SignerType =
                string.Empty;

            workRecord.SignatureImageBase64 =
                string.Empty;

            workRecord.SignedAt =
                null;

            workRecord.DeliveredAt =
                null;

            ClearAdministrativeCorrection(
                workRecord);
        }
    }

    private static string CreateLicensePlateKey(
        string licensePlate)
    {
        return new string(
            (licensePlate
             ?? string.Empty)
            .Where(
                char.IsLetterOrDigit)
            .Select(
                char.ToUpperInvariant)
            .ToArray());
    }

    private static string ResolveStatus(
        WorkRecord workRecord)
    {
        string normalizedStatus =
            (workRecord.Status
             ?? string.Empty)
            .Trim()
            .ToLowerInvariant();

        bool hasDeliveryInformation =
            !string.IsNullOrWhiteSpace(
                workRecord.SignedByName)
            || !string.IsNullOrWhiteSpace(
                workRecord.SignerType)
            || !string.IsNullOrWhiteSpace(
                workRecord.SignatureImageBase64)
            || workRecord.SignedAt.HasValue
            || workRecord.DeliveredAt.HasValue;

        if (normalizedStatus ==
            WorkRecord.DeliveredStatus)
        {
            return WorkRecord.DeliveredStatus;
        }

        if (normalizedStatus ==
            WorkRecord.PendingDeliveryStatus)
        {
            return hasDeliveryInformation
                ? WorkRecord.DeliveredStatus
                : WorkRecord.PendingDeliveryStatus;
        }

        if (string.IsNullOrWhiteSpace(
                normalizedStatus))
        {
            return hasDeliveryInformation
                ? WorkRecord.DeliveredStatus
                : WorkRecord.PendingDeliveryStatus;
        }

        return normalizedStatus;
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
            WorkRecord workRecord)
    {
        var fields =
            new Dictionary<string, object>
            {
                ["companyId"] = new
                {
                    stringValue =
                        workRecord.CompanyId
                },

                ["companyNameSnapshot"] = new
                {
                    stringValue =
                        workRecord.CompanyNameSnapshot
                },

                ["serviceDate"] = new
                {
                    stringValue =
                        workRecord.ServiceDate.ToString(
                            "yyyy-MM-dd",
                            CultureInfo.InvariantCulture)
                },

                ["licensePlate"] = new
                {
                    stringValue =
                        workRecord.LicensePlate
                },

                ["licensePlateKey"] = new
                {
                    stringValue =
                        workRecord.LicensePlateKey
                },

                ["vehicleModel"] = new
                {
                    stringValue =
                        workRecord.VehicleModel
                },

                ["vehicleColor"] = new
                {
                    stringValue =
                        workRecord.VehicleColor
                },

                /*
                 * Firestore REST representa los booleanos
                 * mediante la propiedad booleanValue.
                 */
                ["hasBabySeat"] = new
                {
                    booleanValue =
                        workRecord.HasBabySeat
                },

                ["service"] = new
                {
                    stringValue =
                        workRecord.Service
                },

                ["workerId"] = new
                {
                    stringValue =
                        workRecord.WorkerId
                },

                ["workerNameSnapshot"] = new
                {
                    stringValue =
                        workRecord.WorkerNameSnapshot
                },

                ["status"] = new
                {
                    stringValue =
                        workRecord.Status
                },

                ["signedByName"] = new
                {
                    stringValue =
                        workRecord.SignedByName
                },

                ["signerType"] = new
                {
                    stringValue =
                        workRecord.SignerType
                },

                ["signatureImageBase64"] = new
                {
                    bytesValue =
                        workRecord.SignatureImageBase64
                },

                ["signatureContentType"] = new
                {
                    stringValue =
                        workRecord.SignatureContentType
                },

                ["signedAt"] =
                    CreateNullableTimestamp(
                        workRecord.SignedAt),

                ["deliveredAt"] =
                    CreateNullableTimestamp(
                        workRecord.DeliveredAt),

                ["registeredByUserId"] = new
                {
                    stringValue =
                        workRecord.RegisteredByUserId
                },

                ["registeredByNameSnapshot"] = new
                {
                    stringValue =
                        workRecord.RegisteredByNameSnapshot
                },

                ["createdAt"] = new
                {
                    timestampValue =
                        workRecord.CreatedAt
                            .ToUniversalTime()
                            .ToString(
                                "O",
                                CultureInfo.InvariantCulture)
                },

                ["updatedAt"] =
                    CreateNullableTimestamp(
                        workRecord.UpdatedAt),

                ["updatedByUserId"] = new
                {
                    stringValue =
                        workRecord.UpdatedByUserId
                }
            };

        if (HasAdministrativeCorrection(
                workRecord))
        {
            fields["correctionReason"] = new
            {
                stringValue =
                    workRecord.CorrectionReason
            };

            fields["correctedAt"] =
                CreateNullableTimestamp(
                    workRecord.CorrectedAt);

            fields["correctedByUserId"] = new
            {
                stringValue =
                    workRecord.CorrectedByUserId
            };

            fields["correctedByNameSnapshot"] = new
            {
                stringValue =
                    workRecord.CorrectedByNameSnapshot
            };
        }

        return fields;
    }

    private static object CreateNullableTimestamp(
        DateTime? value)
    {
        if (!value.HasValue)
        {
            return new
            {
                nullValue = "NULL_VALUE"
            };
        }

        return new
        {
            timestampValue =
                value.Value
                    .ToUniversalTime()
                    .ToString(
                        "O",
                        CultureInfo.InvariantCulture)
        };
    }

    private static WorkRecord ParseDocument(
        JsonElement document)
    {
        string documentName =
            document
                .GetProperty("name")
                .GetString()
            ?? string.Empty;

        string id =
            documentName
                .Split('/')
                .LastOrDefault()
            ?? string.Empty;

        JsonElement fields =
            document.GetProperty("fields");

        string signatureContentType =
            GetStringField(
                fields,
                "signatureContentType");

        if (string.IsNullOrWhiteSpace(
                signatureContentType))
        {
            signatureContentType =
                "image/png";
        }

        string signedByName =
            GetStringField(
                fields,
                "signedByName");

        string signerType =
            GetStringField(
                fields,
                "signerType");

        string signatureImageBase64 =
            GetBytesField(
                fields,
                "signatureImageBase64");

        DateTime? signedAt =
            GetNullableTimestampField(
                fields,
                "signedAt");

        DateTime? deliveredAt =
            GetNullableTimestampField(
                fields,
                "deliveredAt");

        string status =
            GetStringField(
                fields,
                "status");

        bool hasDeliveryInformation =
            !string.IsNullOrWhiteSpace(
                signedByName)
            || !string.IsNullOrWhiteSpace(
                signerType)
            || !string.IsNullOrWhiteSpace(
                signatureImageBase64)
            || signedAt.HasValue
            || deliveredAt.HasValue;

        if (status ==
            WorkRecord.DeliveredStatus)
        {
            status =
                WorkRecord.DeliveredStatus;
        }
        else if (status ==
                 WorkRecord.PendingDeliveryStatus)
        {
            status =
                hasDeliveryInformation
                    ? WorkRecord.DeliveredStatus
                    : WorkRecord.PendingDeliveryStatus;
        }
        else
        {
            status =
                hasDeliveryInformation
                    ? WorkRecord.DeliveredStatus
                    : WorkRecord.PendingDeliveryStatus;
        }

        if (status ==
                WorkRecord.DeliveredStatus
            && !signedAt.HasValue)
        {
            signedAt =
                deliveredAt;
        }

        if (status ==
                WorkRecord.DeliveredStatus
            && !deliveredAt.HasValue)
        {
            deliveredAt =
                signedAt;
        }

        return new WorkRecord
        {
            Id =
                id,

            CompanyId =
                GetStringField(
                    fields,
                    "companyId"),

            CompanyNameSnapshot =
                GetStringField(
                    fields,
                    "companyNameSnapshot"),

            ServiceDate =
                GetDateField(
                    fields,
                    "serviceDate"),

            LicensePlate =
                GetStringField(
                    fields,
                    "licensePlate"),

            LicensePlateKey =
                ResolveLicensePlateKey(
                    fields),

            VehicleModel =
                GetStringField(
                    fields,
                    "vehicleModel"),

            VehicleColor =
                GetStringField(
                    fields,
                    "vehicleColor"),

            /*
             * Si el documento es antiguo y no contiene el campo,
             * GetBooleanField devuelve false.
             */
            HasBabySeat =
                GetBooleanField(
                    fields,
                    "hasBabySeat"),

            Service =
                GetStringField(
                    fields,
                    "service"),

            WorkerId =
                GetStringField(
                    fields,
                    "workerId"),

            WorkerNameSnapshot =
                GetStringField(
                    fields,
                    "workerNameSnapshot"),

            Status =
                status,

            SignedByName =
                signedByName,

            SignerType =
                signerType,

            SignatureImageBase64 =
                signatureImageBase64,

            SignatureContentType =
                signatureContentType,

            SignedAt =
                signedAt,

            DeliveredAt =
                deliveredAt,

            RegisteredByUserId =
                GetStringField(
                    fields,
                    "registeredByUserId"),

            RegisteredByNameSnapshot =
                GetStringField(
                    fields,
                    "registeredByNameSnapshot"),

            CreatedAt =
                GetTimestampField(
                    fields,
                    "createdAt"),

            UpdatedAt =
                GetNullableTimestampField(
                    fields,
                    "updatedAt"),

            UpdatedByUserId =
                GetStringField(
                    fields,
                    "updatedByUserId"),

            CorrectionReason =
                GetStringField(
                    fields,
                    "correctionReason"),

            CorrectedAt =
                GetNullableTimestampField(
                    fields,
                    "correctedAt"),

            CorrectedByUserId =
                GetStringField(
                    fields,
                    "correctedByUserId"),

            CorrectedByNameSnapshot =
                GetStringField(
                    fields,
                    "correctedByNameSnapshot")
        };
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

    /*
     * Lee un booleano de Firestore de forma segura.
     * Los documentos anteriores a esta función devolverán false.
     */
    private static bool GetBooleanField(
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

        if (value.ValueKind != JsonValueKind.True
            && value.ValueKind != JsonValueKind.False)
        {
            return false;
        }

        return value.GetBoolean();
    }

    private static string ResolveLicensePlateKey(
        JsonElement fields)
    {
        string storedKey =
            GetStringField(
                fields,
                "licensePlateKey");

        if (!string.IsNullOrWhiteSpace(
                storedKey))
        {
            return storedKey
                .Trim()
                .ToUpperInvariant();
        }

        return CreateLicensePlateKey(
            GetStringField(
                fields,
                "licensePlate"));
    }

    private static string GetBytesField(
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
                "bytesValue",
                out JsonElement value))
        {
            return string.Empty;
        }

        return value.GetString()
            ?? string.Empty;
    }

    private static DateTime GetDateField(
        JsonElement fields,
        string fieldName)
    {
        string value =
            GetStringField(
                fields,
                fieldName);

        if (DateTime.TryParseExact(
                value,
                "yyyy-MM-dd",
                CultureInfo.InvariantCulture,
                DateTimeStyles.None,
                out DateTime parsedDate))
        {
            return parsedDate;
        }

        return DateTime.Today;
    }

    private static DateTime GetTimestampField(
        JsonElement fields,
        string fieldName)
    {
        DateTime? value =
            GetNullableTimestampField(
                fields,
                fieldName);

        return value
            ?? DateTime.UtcNow;
    }

    private static DateTime? GetNullableTimestampField(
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

        if (DateTime.TryParse(
                timestamp,
                CultureInfo.InvariantCulture,
                DateTimeStyles.RoundtripKind,
                out DateTime parsedTimestamp))
        {
            return parsedTimestamp;
        }

        return null;
    }

    private static void ValidateWorkRecord(
        WorkRecord workRecord)
    {
        if (string.IsNullOrWhiteSpace(
                workRecord.CompanyId))
        {
            throw new ArgumentException(
                "Debes seleccionar una empresa.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.CompanyNameSnapshot))
        {
            throw new ArgumentException(
                "El nombre de la empresa es obligatorio.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.WorkerId))
        {
            throw new ArgumentException(
                "Debes seleccionar al trabajador que realizó el servicio.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.WorkerNameSnapshot))
        {
            throw new ArgumentException(
                "El nombre del trabajador es obligatorio.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.LicensePlate))
        {
            throw new ArgumentException(
                "La matrícula del vehículo es obligatoria.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.LicensePlateKey)
            || workRecord.LicensePlateKey.Length > 20
            || workRecord.LicensePlateKey.Any(
                character =>
                    !IsAsciiLetterOrDigit(
                        character)))
        {
            throw new ArgumentException(
                "La matrícula solo puede contener letras, números y separadores.");
        }

        if (workRecord.LicensePlate.Length > 20)
        {
            throw new ArgumentException(
                "La matrícula no puede superar los 20 caracteres.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.VehicleModel))
        {
            throw new ArgumentException(
                "El modelo del vehículo es obligatorio.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.VehicleColor))
        {
            throw new ArgumentException(
                "El color del vehículo es obligatorio.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.Service))
        {
            throw new ArgumentException(
                "Debes indicar el servicio realizado.");
        }

        if (workRecord.Status !=
                WorkRecord.PendingDeliveryStatus
            && workRecord.Status !=
                WorkRecord.DeliveredStatus)
        {
            throw new ArgumentException(
                "El estado del registro no es válido.");
        }

        if (workRecord.Status ==
            WorkRecord.DeliveredStatus)
        {
            ValidateDeliveredRecord(
                workRecord);
        }

        ValidateAdministrativeCorrection(
            workRecord);
    }

    private static bool IsAsciiLetterOrDigit(
        char character)
    {
        return character >= 'A'
                && character <= 'Z'
            || character >= '0'
                && character <= '9';
    }

    private static void ValidateDeliveredRecord(
        WorkRecord workRecord)
    {
        if (string.IsNullOrWhiteSpace(
                workRecord.SignedByName))
        {
            throw new ArgumentException(
                "Debes indicar quién recibió el vehículo.");
        }

        if (workRecord.SignerType !=
                "company_employee"
            && workRecord.SignerType !=
                "owner")
        {
            throw new ArgumentException(
                "El tipo de firmante no es válido.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.SignatureImageBase64))
        {
            throw new ArgumentException(
                "La firma es obligatoria para completar la entrega.");
        }

        ValidateSignatureImage(
            workRecord.SignatureImageBase64);

        if (!workRecord.SignedAt.HasValue)
        {
            throw new ArgumentException(
                "La fecha de firma es obligatoria para completar la entrega.");
        }

        if (!workRecord.DeliveredAt.HasValue)
        {
            throw new ArgumentException(
                "La fecha de entrega es obligatoria.");
        }

        if (workRecord.DeliveredAt.Value <
            workRecord.SignedAt.Value)
        {
            throw new ArgumentException(
                "La fecha de entrega no puede ser anterior a la fecha de firma.");
        }
    }

    private static void ValidateSignatureImage(
        string signatureImageBase64)
    {
        try
        {
            byte[] signatureBytes =
                Convert.FromBase64String(
                    signatureImageBase64);

            if (signatureBytes.Length == 0)
            {
                throw new ArgumentException(
                    "La firma está vacía.");
            }

            if (signatureBytes.Length >
                MaximumSignatureSizeBytes)
            {
                throw new ArgumentException(
                    "La firma supera el tamaño máximo permitido de 300 KB.");
            }
        }
        catch (FormatException)
        {
            throw new ArgumentException(
                "El formato de la firma no es válido.");
        }
    }

    private static void ValidateAdministrativeCorrection(
        WorkRecord workRecord)
    {
        if (!HasAdministrativeCorrection(
                workRecord))
        {
            return;
        }

        if (workRecord.Status !=
            WorkRecord.DeliveredStatus)
        {
            throw new ArgumentException(
                "Solo pueden auditarse correcciones de vehículos entregados.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.CorrectionReason))
        {
            throw new ArgumentException(
                "Debes indicar el motivo de la corrección.");
        }

        if (workRecord.CorrectionReason.Length >
            500)
        {
            throw new ArgumentException(
                "El motivo de la corrección no puede superar los 500 caracteres.");
        }

        if (!workRecord.CorrectedAt.HasValue)
        {
            throw new ArgumentException(
                "La fecha de corrección es obligatoria.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.CorrectedByUserId))
        {
            throw new ArgumentException(
                "No se pudo identificar al usuario que realizó la corrección.");
        }

        if (string.IsNullOrWhiteSpace(
                workRecord.CorrectedByNameSnapshot))
        {
            throw new ArgumentException(
                "No se pudo obtener el nombre del usuario que realizó la corrección.");
        }
    }

    private static bool HasAdministrativeCorrection(
        WorkRecord workRecord)
    {
        return !string.IsNullOrWhiteSpace(
                workRecord.CorrectionReason)
            || workRecord.CorrectedAt.HasValue
            || !string.IsNullOrWhiteSpace(
                workRecord.CorrectedByUserId)
            || !string.IsNullOrWhiteSpace(
                workRecord.CorrectedByNameSnapshot);
    }

    private static void ClearAdministrativeCorrection(
        WorkRecord workRecord)
    {
        workRecord.CorrectionReason =
            string.Empty;

        workRecord.CorrectedAt =
            null;

        workRecord.CorrectedByUserId =
            string.Empty;

        workRecord.CorrectedByNameSnapshot =
            string.Empty;
    }

    private static void EnsureSuccessfulResponse(
        HttpResponseMessage response,
        string responseBody)
    {
        if (response.IsSuccessStatusCode)
        {
            return;
        }

        string errorMessage =
            "Firestore rechazó la operación.";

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
                errorMessage =
                    message.GetString()
                    ?? errorMessage;
            }
        }
        catch (JsonException)
        {
            // Se conserva el mensaje general.
        }

        throw new InvalidOperationException(
            errorMessage);
    }

    private static bool IsWriteConflict(
        HttpResponseMessage response,
        string responseBody)
    {
        if (response.StatusCode ==
            System.Net.HttpStatusCode.Conflict)
        {
            return true;
        }

        try
        {
            using JsonDocument document =
                JsonDocument.Parse(
                    responseBody);

            if (!document.RootElement.TryGetProperty(
                    "error",
                    out JsonElement error)
                || !error.TryGetProperty(
                    "status",
                    out JsonElement status))
            {
                return false;
            }

            string firestoreStatus =
                status.GetString()
                ?? string.Empty;

            return firestoreStatus ==
                    "ALREADY_EXISTS"
                || firestoreStatus ==
                    "FAILED_PRECONDITION"
                || firestoreStatus ==
                    "ABORTED";
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static void ThrowLicensePlateUnavailable(
        string licensePlate)
    {
        throw new InvalidOperationException(
            $"El vehículo {licensePlate} ya tiene una entrega pendiente. " +
            "Debes completar esa entrega antes de registrarlo nuevamente.");
    }

    private void EnsureAuthenticated()
    {
        if (!_userSession.IsAuthenticated)
        {
            throw new InvalidOperationException(
                "La sesión del usuario no está activa.");
        }
    }

    private sealed record ActiveVehicleLock(
        string WorkRecordId);
}