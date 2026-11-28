using System;

namespace CarWashManager.App.Features.Authentication.Models;

public sealed class OperatorSessionInfo
{
    public string OperatorUserId { get; init; } =
        string.Empty;

    public string OperatorNameSnapshot { get; init; } =
        string.Empty;

    public DateTimeOffset StartedAt { get; init; }
}