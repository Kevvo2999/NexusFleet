namespace CarWashManager.App.Data.Entities;

public sealed class Worker
{
    public string Id { get; set; } = string.Empty;

    public string FullName { get; set; } = string.Empty;

    public bool IsActive { get; set; } = true;

    public DateTime CreatedAt { get; set; } =
        DateTime.UtcNow;

    public string CreatedByUserId { get; set; } =
        string.Empty;
}