using System;

namespace CarWashManager.App.Data.Entities;

public sealed class WorkRecord
{
    public const string PendingDeliveryStatus =
        "pending_delivery";

    public const string DeliveredStatus =
        "delivered";

    public string Id { get; set; } =
        string.Empty;

    public string CompanyId { get; set; } =
        string.Empty;

    public string CompanyNameSnapshot { get; set; } =
        string.Empty;

    public DateTime ServiceDate { get; set; } =
        DateTime.Today;

    public string LicensePlate { get; set; } =
        string.Empty;

    /*
     * Versión canónica de la matrícula utilizada para
     * impedir que un mismo vehículo tenga dos entregas
     * pendientes.
     *
     * Ejemplo:
     * ABC-1234, ABC 1234 y abc1234 producen ABC1234.
     */
    public string LicensePlateKey { get; set; } =
        string.Empty;

    public string VehicleModel { get; set; } =
        string.Empty;

    public string VehicleColor { get; set; } =
        string.Empty;

    /*
     * Indica si el vehículo contiene una silla para bebé.
     *
     * Los registros antiguos que no tengan todavía este
     * campo serán interpretados con el valor false.
     */
    public bool HasBabySeat { get; set; }

    public string Service { get; set; } =
        string.Empty;

    public string WorkerId { get; set; } =
        string.Empty;

    public string WorkerNameSnapshot { get; set; } =
        string.Empty;

    public string Status { get; set; } =
        PendingDeliveryStatus;

    public string SignedByName { get; set; } =
        string.Empty;

    public string SignerType { get; set; } =
        string.Empty;

    public string SignatureImageBase64 { get; set; } =
        string.Empty;

    public string SignatureContentType { get; set; } =
        "image/png";

    public DateTime? SignedAt { get; set; }

    public DateTime? DeliveredAt { get; set; }

    public string RegisteredByUserId { get; set; } =
        string.Empty;

    public string RegisteredByNameSnapshot { get; set; } =
        string.Empty;

    public DateTime CreatedAt { get; set; } =
        DateTime.UtcNow;

    public DateTime? UpdatedAt { get; set; }

    public string UpdatedByUserId { get; set; } =
        string.Empty;

    /*
     * Auditoría de la última corrección administrativa
     * realizada después de la entrega.
     */

    public string CorrectionReason { get; set; } =
        string.Empty;

    public DateTime? CorrectedAt { get; set; }

    public string CorrectedByUserId { get; set; } =
        string.Empty;

    public string CorrectedByNameSnapshot { get; set; } =
        string.Empty;

    /*
     * Propiedad utilizada únicamente por la interfaz.
     * No se guarda como un campo adicional en Firestore.
     */
    public bool HasAdministrativeCorrection =>
        !string.IsNullOrWhiteSpace(
            CorrectionReason)
        && CorrectedAt.HasValue
        && !string.IsNullOrWhiteSpace(
            CorrectedByUserId);
}