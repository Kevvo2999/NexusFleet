using System.Globalization;

namespace CarWashManager.App.Core.Converters;

public sealed class UtcToLocalDateTimeConverter : IValueConverter
{
    public object Convert(
        object? value,
        Type targetType,
        object? parameter,
        CultureInfo culture)
    {
        if (value is not DateTime dateTime)
        {
            return value
                   ?? DateTime.MinValue;
        }

        return dateTime.Kind == DateTimeKind.Unspecified
            ? DateTime.SpecifyKind(
                    dateTime,
                    DateTimeKind.Utc)
                .ToLocalTime()
            : dateTime.ToLocalTime();
    }

    public object ConvertBack(
        object? value,
        Type targetType,
        object? parameter,
        CultureInfo culture)
    {
        throw new NotSupportedException();
    }
}