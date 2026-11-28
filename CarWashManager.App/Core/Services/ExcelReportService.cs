using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Data.Entities;
using ClosedXML.Excel;
using ClosedXML.Excel.Drawings;
using Microsoft.Maui.Storage;

namespace CarWashManager.App.Core.Services;

public sealed class ExcelReportService : IExcelReportService
{
    private static readonly XLColor PrimaryColor =
        XLColor.FromHtml("#1F4E78");

    private static readonly XLColor AlternateRowColor =
        XLColor.FromHtml("#F4F7FA");

    private static readonly XLColor TotalColor =
        XLColor.FromHtml("#DDEBF7");

    private static readonly XLColor DeliveredColor =
        XLColor.FromHtml("#15803D");

    private static readonly XLColor PendingColor =
        XLColor.FromHtml("#C2410C");

    public Task<string> GenerateCompanyReportAsync(
        Company company,
        IReadOnlyList<WorkRecord> records,
        DateTime startDate,
        DateTime endDate,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(company);
        ArgumentNullException.ThrowIfNull(records);

        cancellationToken.ThrowIfCancellationRequested();

        if (string.IsNullOrWhiteSpace(company.Id))
        {
            throw new ArgumentException(
                "La empresa no tiene un identificador válido.",
                nameof(company));
        }

        if (endDate.Date < startDate.Date)
        {
            throw new ArgumentException(
                "La fecha final no puede ser anterior a la fecha inicial.");
        }

        /*
         * El Excel oficial solo incluye vehículos entregados.
         *
         * Los vehículos pendientes continúan visibles dentro de la
         * aplicación, pero no forman parte del reporte final.
         */
        List<WorkRecord> filteredRecords = records
            .Where(record =>
                record.CompanyId == company.Id
                && IsDelivered(record)
                && record.ServiceDate.Date >= startDate.Date
                && record.ServiceDate.Date <= endDate.Date)
            .OrderBy(record => record.ServiceDate)
            .ThenBy(record => record.CreatedAt)
            .ToList();

        string reportsDirectory = Path.Combine(
            FileSystem.CacheDirectory,
            "Reports");

        Directory.CreateDirectory(reportsDirectory);

        string safeCompanyName =
            SanitizeFileName(company.Name);

        string reportType =
            startDate.Date == endDate.Date
                ? "Diario"
                : "Periodo";

        string fileName =
            $"Reporte_{safeCompanyName}_{reportType}_" +
            $"{startDate:dd-MM-yyyy}_" +
            $"{endDate:dd-MM-yyyy}.xlsx";

        string filePath = Path.Combine(
            reportsDirectory,
            fileName);

        var signatureStreams =
            new List<MemoryStream>();

        try
        {
            using var workbook =
                new XLWorkbook();

            CreateSummaryWorksheet(
                workbook,
                company,
                filteredRecords,
                startDate,
                endDate);

            CreateDetailWorksheet(
                workbook,
                company,
                filteredRecords,
                startDate,
                endDate,
                signatureStreams,
                cancellationToken);

            CreateSignaturesWorksheet(
                workbook,
                company,
                filteredRecords,
                startDate,
                endDate,
                signatureStreams,
                cancellationToken);

            if (startDate.Date != endDate.Date)
            {
                CreateDailySummaryWorksheet(
                    workbook,
                    company,
                    filteredRecords,
                    startDate,
                    endDate);
            }

            cancellationToken
                .ThrowIfCancellationRequested();

            workbook.SaveAs(filePath);
        }
        finally
        {
            foreach (MemoryStream stream
                     in signatureStreams)
            {
                stream.Dispose();
            }
        }

        return Task.FromResult(filePath);
    }

    private static void CreateSummaryWorksheet(
        XLWorkbook workbook,
        Company company,
        IReadOnlyList<WorkRecord> records,
        DateTime startDate,
        DateTime endDate)
    {
        IXLWorksheet worksheet =
            workbook.Worksheets.Add("Resumen");

        worksheet.ShowGridLines = false;

        IXLRange titleRange =
            worksheet.Range("A1:F2");

        titleRange.Merge();

        titleRange.Value =
            startDate.Date == endDate.Date
                ? "REPORTE DIARIO DE SERVICIOS"
                : "REPORTE DE SERVICIOS DE VEHÍCULOS";

        ApplyTitleStyle(titleRange);

        worksheet.Row(1).Height = 26;
        worksheet.Row(2).Height = 26;

        int deliveredCount =
            records.Count(IsDelivered);

        int pendingCount =
            records.Count - deliveredCount;

        int babySeatCount =
            records.Count(record =>
                record.HasBabySeat);

        int workersCount = records
            .Select(GetWorkerDisplayName)
            .Where(name =>
                name != "Operador no especificado")
            .Distinct(
                StringComparer.OrdinalIgnoreCase)
            .Count();

        CreateInformationRow(
            worksheet,
            4,
            "Empresa:",
            company.Name);

        CreateInformationRow(
            worksheet,
            5,
            startDate.Date == endDate.Date
                ? "Fecha:"
                : "Período:",
            startDate.Date == endDate.Date
                ? startDate.ToString("dd/MM/yyyy")
                : $"{startDate:dd/MM/yyyy} al " +
                  $"{endDate:dd/MM/yyyy}");

        CreateInformationRow(
            worksheet,
            6,
            "Vehículos registrados:",
            records.Count.ToString());

        CreateInformationRow(
            worksheet,
            7,
            "Vehículos entregados:",
            deliveredCount.ToString());

        CreateInformationRow(
            worksheet,
            8,
            "Pendientes de entrega:",
            pendingCount.ToString());

        CreateInformationRow(
            worksheet,
            9,
            "Trabajadores participantes:",
            workersCount.ToString());

        CreateInformationRow(
            worksheet,
            10,
            "Con silla para bebé:",
            babySeatCount.ToString());

        CreateInformationRow(
            worksheet,
            11,
            "Fecha de generación:",
            DateTime.Now.ToString(
                "dd/MM/yyyy HH:mm"));

        const int tableHeaderRow = 14;

        string[] headers =
        [
            "Fecha",
            "Total",
            "Entregados",
            "Pendientes",
            "Con silla para bebé"
        ];

        for (int column = 1;
             column <= headers.Length;
             column++)
        {
            worksheet.Cell(
                tableHeaderRow,
                column).Value =
                headers[column - 1];
        }

        ApplyHeaderStyle(
            worksheet.Range(
                tableHeaderRow,
                1,
                tableHeaderRow,
                headers.Length));

        List<IGrouping<DateTime, WorkRecord>>
            dailyGroups = records
                .GroupBy(
                    record =>
                        record.ServiceDate.Date)
                .OrderBy(
                    group =>
                        group.Key)
                .ToList();

        int currentRow =
            tableHeaderRow + 1;

        foreach (
            IGrouping<DateTime, WorkRecord>
                dailyGroup in dailyGroups)
        {
            int dailyDelivered =
                dailyGroup.Count(IsDelivered);

            int dailyPending =
                dailyGroup.Count()
                - dailyDelivered;

            worksheet.Cell(currentRow, 1).Value =
                dailyGroup.Key;

            worksheet.Cell(currentRow, 1)
                .Style.DateFormat.Format =
                "dd/MM/yyyy";

            worksheet.Cell(currentRow, 2).Value =
                dailyGroup.Count();

            worksheet.Cell(currentRow, 3).Value =
                dailyDelivered;

            worksheet.Cell(currentRow, 4).Value =
                dailyPending;

            worksheet.Cell(currentRow, 5).Value =
                dailyGroup.Count(record =>
                    record.HasBabySeat);

            ApplyDataRowStyle(
                worksheet.Range(
                    currentRow,
                    1,
                    currentRow,
                    headers.Length),
                currentRow % 2 == 0);

            currentRow++;
        }

        worksheet.Cell(currentRow, 1).Value =
            "TOTAL";

        worksheet.Cell(currentRow, 2).Value =
            records.Count;

        worksheet.Cell(currentRow, 3).Value =
            deliveredCount;

        worksheet.Cell(currentRow, 4).Value =
            pendingCount;

        worksheet.Cell(currentRow, 5).Value =
            babySeatCount;

        ApplyTotalStyle(
            worksheet.Range(
                currentRow,
                1,
                currentRow,
                headers.Length));

        ApplyBorders(
            worksheet.Range(
                tableHeaderRow,
                1,
                currentRow,
                headers.Length));

        worksheet.Column(1).Width = 22;
        worksheet.Column(2).Width = 18;
        worksheet.Column(3).Width = 18;
        worksheet.Column(4).Width = 18;
        worksheet.Column(5).Width = 22;
        worksheet.Column(6).Width = 12;

        worksheet.Range("A4:A11")
            .Style.Font.Bold = true;

        ConfigurePage(
            worksheet,
            XLPageOrientation.Portrait);
    }

    private static void CreateDetailWorksheet(
        XLWorkbook workbook,
        Company company,
        IReadOnlyList<WorkRecord> records,
        DateTime startDate,
        DateTime endDate,
        ICollection<MemoryStream> signatureStreams,
        CancellationToken cancellationToken)
    {
        const int signatureColumn = 13;

        IXLWorksheet worksheet =
            workbook.Worksheets.Add("Detalle");

        worksheet.ShowGridLines = false;

        IXLRange titleRange =
            worksheet.Range("A1:M1");

        titleRange.Merge();

        titleRange.Value =
            "DETALLE DE SERVICIOS";

        ApplyTitleStyle(titleRange);

        worksheet.Row(1).Height = 32;

        IXLRange subtitleRange =
            worksheet.Range("A2:M2");

        subtitleRange.Merge();

        subtitleRange.Value =
            startDate.Date == endDate.Date
                ? $"{company.Name} | " +
                  $"{startDate:dd/MM/yyyy}"
                : $"{company.Name} | " +
                  $"{startDate:dd/MM/yyyy} al " +
                  $"{endDate:dd/MM/yyyy}";

        subtitleRange.Style.Font.Bold = true;
        subtitleRange.Style.Font.FontSize = 11;

        subtitleRange.Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;

        subtitleRange.Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;

        const int headerRow = 4;

        string[] headers =
        [
            "N.º",
            "Fecha de ingreso",
            "Patente",
            "Modelo",
            "Color",
            "Silla para bebé",
            "Servicio",
            "Realizado por",
            "Estado",
            "Fecha de entrega",
            "Recibido por",
            "Cuenta de registro",
            "Firma"
        ];

        for (int column = 1;
             column <= headers.Length;
             column++)
        {
            worksheet.Cell(
                headerRow,
                column).Value =
                headers[column - 1];
        }

        ApplyHeaderStyle(
            worksheet.Range(
                headerRow,
                1,
                headerRow,
                headers.Length));

        int currentRow =
            headerRow + 1;

        int number = 1;

        foreach (WorkRecord record
                 in records)
        {
            cancellationToken
                .ThrowIfCancellationRequested();

            worksheet.Cell(currentRow, 1).Value =
                number;

            worksheet.Cell(currentRow, 2).Value =
                record.ServiceDate;

            worksheet.Cell(currentRow, 2)
                .Style.DateFormat.Format =
                "dd/MM/yyyy";

            worksheet.Cell(currentRow, 3).Value =
                record.LicensePlate;

            worksheet.Cell(currentRow, 4).Value =
                record.VehicleModel;

            worksheet.Cell(currentRow, 5).Value =
                record.VehicleColor;

            worksheet.Cell(currentRow, 6).Value =
                record.HasBabySeat
                    ? "Sí"
                    : "No";

            SetBabySeatCellStyle(
                worksheet.Cell(currentRow, 6),
                record.HasBabySeat);

            worksheet.Cell(currentRow, 7).Value =
                record.Service;

            worksheet.Cell(currentRow, 8).Value =
                GetWorkerDisplayName(record);

            worksheet.Cell(currentRow, 9).Value =
                GetStatusDisplayName(record);

            ApplyStatusStyle(
                worksheet.Cell(currentRow, 9),
                record);

            SetDeliveryDateCell(
                worksheet.Cell(currentRow, 10),
                record);

            worksheet.Cell(currentRow, 11).Value =
                GetSignerDisplayName(record);

            worksheet.Cell(currentRow, 12).Value =
                GetRegisteredByDisplayName(record);

            worksheet.Row(currentRow).Height = 58;

            ApplyDataRowStyle(
                worksheet.Range(
                    currentRow,
                    1,
                    currentRow,
                    headers.Length),
                number % 2 == 0);

            AddSignatureToWorksheet(
                worksheet,
                record,
                currentRow,
                signatureColumn,
                $"Firma_Detalle_{number}",
                signatureStreams);

            currentRow++;
            number++;
        }

        int lastDataRow =
            Math.Max(
                headerRow,
                currentRow - 1);

        ApplyBorders(
            worksheet.Range(
                headerRow,
                1,
                lastDataRow,
                headers.Length));

        if (lastDataRow > headerRow)
        {
            worksheet.Range(
                    headerRow,
                    1,
                    lastDataRow,
                    headers.Length)
                .SetAutoFilter();
        }

        worksheet.SheetView
            .FreezeRows(headerRow);

        worksheet.Column(1).Width = 7;
        worksheet.Column(2).Width = 17;
        worksheet.Column(3).Width = 15;
        worksheet.Column(4).Width = 22;
        worksheet.Column(5).Width = 16;
        worksheet.Column(6).Width = 18;
        worksheet.Column(7).Width = 30;
        worksheet.Column(8).Width = 24;
        worksheet.Column(9).Width = 22;
        worksheet.Column(10).Width = 21;
        worksheet.Column(11).Width = 24;
        worksheet.Column(12).Width = 25;
        worksheet.Column(13).Width = 21;

        worksheet.Column(7)
            .Style.Alignment.WrapText = true;

        worksheet.Column(8)
            .Style.Alignment.WrapText = true;

        worksheet.Column(9)
            .Style.Alignment.WrapText = true;

        worksheet.Column(10)
            .Style.Alignment.WrapText = true;

        worksheet.Column(11)
            .Style.Alignment.WrapText = true;

        worksheet.Column(12)
            .Style.Alignment.WrapText = true;

        worksheet.Range(
                headerRow,
                1,
                lastDataRow,
                headers.Length)
            .Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;

        ConfigurePage(
            worksheet,
            XLPageOrientation.Landscape);
    }

    private static void CreateSignaturesWorksheet(
        XLWorkbook workbook,
        Company company,
        IReadOnlyList<WorkRecord> records,
        DateTime startDate,
        DateTime endDate,
        ICollection<MemoryStream> signatureStreams,
        CancellationToken cancellationToken)
    {
        const int signatureColumn = 9;

        IXLWorksheet worksheet =
            workbook.Worksheets.Add("Firmas");

        worksheet.ShowGridLines = false;

        IXLRange titleRange =
            worksheet.Range("A1:I1");

        titleRange.Merge();

        titleRange.Value =
            "CONTROL DE ENTREGAS Y FIRMAS";

        ApplyTitleStyle(titleRange);

        worksheet.Row(1).Height = 32;

        IXLRange subtitleRange =
            worksheet.Range("A2:I2");

        subtitleRange.Merge();

        subtitleRange.Value =
            startDate.Date == endDate.Date
                ? $"{company.Name} | " +
                  $"{startDate:dd/MM/yyyy}"
                : $"{company.Name} | " +
                  $"{startDate:dd/MM/yyyy} al " +
                  $"{endDate:dd/MM/yyyy}";

        subtitleRange.Style.Font.Bold = true;

        subtitleRange.Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;

        subtitleRange.Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;

        const int headerRow = 4;

        string[] headers =
        [
            "N.º",
            "Fecha de ingreso",
            "Patente",
            "Silla para bebé",
            "Estado",
            "Fecha de entrega",
            "Realizado por",
            "Recibido por",
            "Firma"
        ];

        for (int column = 1;
             column <= headers.Length;
             column++)
        {
            worksheet.Cell(
                headerRow,
                column).Value =
                headers[column - 1];
        }

        ApplyHeaderStyle(
            worksheet.Range(
                headerRow,
                1,
                headerRow,
                headers.Length));

        int currentRow =
            headerRow + 1;

        int number = 1;

        foreach (WorkRecord record
                 in records)
        {
            cancellationToken
                .ThrowIfCancellationRequested();

            worksheet.Cell(currentRow, 1).Value =
                number;

            worksheet.Cell(currentRow, 2).Value =
                record.ServiceDate;

            worksheet.Cell(currentRow, 2)
                .Style.DateFormat.Format =
                "dd/MM/yyyy";

            worksheet.Cell(currentRow, 3).Value =
                record.LicensePlate;

            worksheet.Cell(currentRow, 4).Value =
                record.HasBabySeat
                    ? "Sí"
                    : "No";

            SetBabySeatCellStyle(
                worksheet.Cell(currentRow, 4),
                record.HasBabySeat);

            worksheet.Cell(currentRow, 5).Value =
                GetStatusDisplayName(record);

            ApplyStatusStyle(
                worksheet.Cell(currentRow, 5),
                record);

            SetDeliveryDateCell(
                worksheet.Cell(currentRow, 6),
                record);

            worksheet.Cell(currentRow, 7).Value =
                GetWorkerDisplayName(record);

            worksheet.Cell(currentRow, 8).Value =
                GetSignerDisplayName(record);

            worksheet.Row(currentRow).Height = 58;

            ApplyDataRowStyle(
                worksheet.Range(
                    currentRow,
                    1,
                    currentRow,
                    headers.Length),
                number % 2 == 0);

            AddSignatureToWorksheet(
                worksheet,
                record,
                currentRow,
                signatureColumn,
                $"Firma_Control_{number}",
                signatureStreams,
                width: 130,
                height: 44);

            currentRow++;
            number++;
        }

        int lastDataRow =
            Math.Max(
                headerRow,
                currentRow - 1);

        ApplyBorders(
            worksheet.Range(
                headerRow,
                1,
                lastDataRow,
                headers.Length));

        if (lastDataRow > headerRow)
        {
            worksheet.Range(
                    headerRow,
                    1,
                    lastDataRow,
                    headers.Length)
                .SetAutoFilter();
        }

        worksheet.SheetView
            .FreezeRows(headerRow);

        worksheet.Column(1).Width = 7;
        worksheet.Column(2).Width = 18;
        worksheet.Column(3).Width = 17;
        worksheet.Column(4).Width = 18;
        worksheet.Column(5).Width = 22;
        worksheet.Column(6).Width = 21;
        worksheet.Column(7).Width = 27;
        worksheet.Column(8).Width = 27;
        worksheet.Column(9).Width = 25;

        worksheet.Column(5)
            .Style.Alignment.WrapText = true;

        worksheet.Column(6)
            .Style.Alignment.WrapText = true;

        worksheet.Column(7)
            .Style.Alignment.WrapText = true;

        worksheet.Column(8)
            .Style.Alignment.WrapText = true;

        worksheet.Range(
                headerRow,
                1,
                lastDataRow,
                headers.Length)
            .Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;

        ConfigurePage(
            worksheet,
            XLPageOrientation.Landscape);
    }

    private static void CreateDailySummaryWorksheet(
        XLWorkbook workbook,
        Company company,
        IReadOnlyList<WorkRecord> records,
        DateTime startDate,
        DateTime endDate)
    {
        IXLWorksheet worksheet =
            workbook.Worksheets.Add(
                "Resumen diario");

        worksheet.ShowGridLines = false;

        IXLRange titleRange =
            worksheet.Range("A1:E1");

        titleRange.Merge();

        titleRange.Value =
            "RESUMEN DIARIO DE SERVICIOS";

        ApplyTitleStyle(titleRange);

        worksheet.Row(1).Height = 32;

        IXLRange subtitleRange =
            worksheet.Range("A2:E2");

        subtitleRange.Merge();

        subtitleRange.Value =
            $"{company.Name} | " +
            $"{startDate:dd/MM/yyyy} al " +
            $"{endDate:dd/MM/yyyy}";

        subtitleRange.Style.Font.Bold = true;

        subtitleRange.Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;

        const int headerRow = 4;

        string[] headers =
        [
            "Fecha",
            "Total",
            "Entregados",
            "Pendientes",
            "Con silla para bebé"
        ];

        for (int column = 1;
             column <= headers.Length;
             column++)
        {
            worksheet.Cell(
                headerRow,
                column).Value =
                headers[column - 1];
        }

        ApplyHeaderStyle(
            worksheet.Range(
                headerRow,
                1,
                headerRow,
                headers.Length));

        List<IGrouping<DateTime, WorkRecord>>
            dailyGroups = records
                .GroupBy(
                    record =>
                        record.ServiceDate.Date)
                .OrderBy(
                    group =>
                        group.Key)
                .ToList();

        int currentRow =
            headerRow + 1;

        foreach (
            IGrouping<DateTime, WorkRecord>
                dailyGroup in dailyGroups)
        {
            int deliveredCount =
                dailyGroup.Count(IsDelivered);

            int pendingCount =
                dailyGroup.Count()
                - deliveredCount;

            worksheet.Cell(currentRow, 1).Value =
                dailyGroup.Key;

            worksheet.Cell(currentRow, 1)
                .Style.DateFormat.Format =
                "dd/MM/yyyy";

            worksheet.Cell(currentRow, 2).Value =
                dailyGroup.Count();

            worksheet.Cell(currentRow, 3).Value =
                deliveredCount;

            worksheet.Cell(currentRow, 4).Value =
                pendingCount;

            worksheet.Cell(currentRow, 5).Value =
                dailyGroup.Count(record =>
                    record.HasBabySeat);

            ApplyDataRowStyle(
                worksheet.Range(
                    currentRow,
                    1,
                    currentRow,
                    headers.Length),
                currentRow % 2 == 0);

            currentRow++;
        }

        int totalDelivered =
            records.Count(IsDelivered);

        int totalPending =
            records.Count - totalDelivered;

        int totalWithBabySeat =
            records.Count(record =>
                record.HasBabySeat);

        worksheet.Cell(currentRow, 1).Value =
            "TOTAL DEL PERÍODO";

        worksheet.Cell(currentRow, 2).Value =
            records.Count;

        worksheet.Cell(currentRow, 3).Value =
            totalDelivered;

        worksheet.Cell(currentRow, 4).Value =
            totalPending;

        worksheet.Cell(currentRow, 5).Value =
            totalWithBabySeat;

        ApplyTotalStyle(
            worksheet.Range(
                currentRow,
                1,
                currentRow,
                headers.Length));

        ApplyBorders(
            worksheet.Range(
                headerRow,
                1,
                currentRow,
                headers.Length));

        worksheet.Column(1).Width = 22;
        worksheet.Column(2).Width = 18;
        worksheet.Column(3).Width = 18;
        worksheet.Column(4).Width = 18;
        worksheet.Column(5).Width = 22;

        worksheet.SheetView
            .FreezeRows(headerRow);

        ConfigurePage(
            worksheet,
            XLPageOrientation.Portrait);
    }

    private static void SetBabySeatCellStyle(
        IXLCell cell,
        bool hasBabySeat)
    {
        cell.Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;

        cell.Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;

        cell.Style.Font.Bold =
            hasBabySeat;

        cell.Style.Font.FontColor =
            hasBabySeat
                ? PrimaryColor
                : XLColor.Gray;
    }

    private static void AddSignatureToWorksheet(
        IXLWorksheet worksheet,
        WorkRecord record,
        int row,
        int column,
        string pictureName,
        ICollection<MemoryStream> signatureStreams,
        int width = 110,
        int height = 38)
    {
        if (!IsDelivered(record))
        {
            SetSignatureMessage(
                worksheet,
                row,
                column,
                "Firma pendiente",
                PendingColor);

            return;
        }

        if (string.IsNullOrWhiteSpace(
                record.SignatureImageBase64))
        {
            SetSignatureMessage(
                worksheet,
                row,
                column,
                "Sin firma",
                XLColor.Gray);

            return;
        }

        try
        {
            byte[] signatureBytes =
                Convert.FromBase64String(
                    record.SignatureImageBase64);

            var signatureStream =
                new MemoryStream(
                    signatureBytes,
                    writable: false);

            signatureStreams.Add(
                signatureStream);

            worksheet
                .AddPicture(
                    signatureStream,
                    XLPictureFormat.Png,
                    pictureName)
                .MoveTo(
                    worksheet.Cell(
                        row,
                        column),
                    5,
                    4)
                .WithSize(
                    width,
                    height);
        }
        catch (FormatException)
        {
            SetSignatureMessage(
                worksheet,
                row,
                column,
                "Firma no disponible",
                XLColor.Gray);
        }
        catch (ArgumentException)
        {
            SetSignatureMessage(
                worksheet,
                row,
                column,
                "Firma no disponible",
                XLColor.Gray);
        }
    }

    private static void SetSignatureMessage(
        IXLWorksheet worksheet,
        int row,
        int column,
        string message,
        XLColor color)
    {
        worksheet.Cell(row, column).Value =
            message;

        worksheet.Cell(row, column)
            .Style.Font.FontColor =
            color;

        worksheet.Cell(row, column)
            .Style.Font.Bold = true;

        worksheet.Cell(row, column)
            .Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;

        worksheet.Cell(row, column)
            .Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;
    }

    private static void SetDeliveryDateCell(
        IXLCell cell,
        WorkRecord record)
    {
        if (!IsDelivered(record)
            || !record.DeliveredAt.HasValue)
        {
            cell.Value =
                "Pendiente";

            cell.Style.Font.FontColor =
                PendingColor;

            cell.Style.Font.Bold = true;

            cell.Style.Alignment.Horizontal =
                XLAlignmentHorizontalValues.Center;

            return;
        }

        cell.Value =
            record.DeliveredAt.Value;

        cell.Style.DateFormat.Format =
            "dd/MM/yyyy HH:mm";
    }

    private static void ApplyStatusStyle(
        IXLCell cell,
        WorkRecord record)
    {
        cell.Style.Font.Bold = true;

        cell.Style.Font.FontColor =
            IsDelivered(record)
                ? DeliveredColor
                : PendingColor;

        cell.Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;
    }

    private static bool IsDelivered(
        WorkRecord record)
    {
        if (record.Status ==
            WorkRecord.DeliveredStatus)
        {
            return true;
        }

        if (record.Status ==
            WorkRecord.PendingDeliveryStatus)
        {
            return false;
        }

        /*
         * Compatibilidad con registros antiguos
         * que todavía no tengan el campo Status.
         */
        return record.DeliveredAt.HasValue
            || record.SignedAt.HasValue
            || !string.IsNullOrWhiteSpace(
                record.SignatureImageBase64)
            || !string.IsNullOrWhiteSpace(
                record.SignedByName);
    }

    private static string GetStatusDisplayName(
        WorkRecord record)
    {
        return IsDelivered(record)
            ? "Entregado"
            : "Pendiente de entrega";
    }

    private static string GetWorkerDisplayName(
        WorkRecord record)
    {
        return string.IsNullOrWhiteSpace(
                record.WorkerNameSnapshot)
            ? "Operador no especificado"
            : record.WorkerNameSnapshot.Trim();
    }

    private static string GetSignerDisplayName(
        WorkRecord record)
    {
        if (!IsDelivered(record))
        {
            return "Pendiente de entrega";
        }

        return string.IsNullOrWhiteSpace(
                record.SignedByName)
            ? "No especificado"
            : record.SignedByName.Trim();
    }

    private static string GetRegisteredByDisplayName(
        WorkRecord record)
    {
        return string.IsNullOrWhiteSpace(
                record.RegisteredByNameSnapshot)
            ? "Cuenta no especificada"
            : record.RegisteredByNameSnapshot.Trim();
    }

    private static void CreateInformationRow(
        IXLWorksheet worksheet,
        int row,
        string label,
        string value)
    {
        worksheet.Cell(row, 1).Value =
            label;

        worksheet.Cell(row, 1)
            .Style.Font.Bold = true;

        IXLRange valueRange =
            worksheet.Range(
                row,
                2,
                row,
                6);

        valueRange.Merge();

        valueRange.Value =
            value;

        valueRange.Style.Fill.BackgroundColor =
            XLColor.FromHtml("#F7F9FB");

        valueRange.Style.Border.BottomBorder =
            XLBorderStyleValues.Thin;

        valueRange.Style.Border.BottomBorderColor =
            XLColor.FromHtml("#D1D5DB");
    }

    private static void ApplyTitleStyle(
        IXLRange range)
    {
        range.Style.Fill.BackgroundColor =
            PrimaryColor;

        range.Style.Font.FontColor =
            XLColor.White;

        range.Style.Font.Bold = true;
        range.Style.Font.FontSize = 18;

        range.Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;

        range.Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;
    }

    private static void ApplyHeaderStyle(
        IXLRange range)
    {
        range.Style.Fill.BackgroundColor =
            PrimaryColor;

        range.Style.Font.FontColor =
            XLColor.White;

        range.Style.Font.Bold = true;

        range.Style.Alignment.Horizontal =
            XLAlignmentHorizontalValues.Center;

        range.Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;

        range.Style.Alignment.WrapText = true;
    }

    private static void ApplyDataRowStyle(
        IXLRange range,
        bool useAlternateColor)
    {
        if (useAlternateColor)
        {
            range.Style.Fill.BackgroundColor =
                AlternateRowColor;
        }

        range.Style.Alignment.Vertical =
            XLAlignmentVerticalValues.Center;
    }

    private static void ApplyTotalStyle(
        IXLRange range)
    {
        range.Style.Fill.BackgroundColor =
            TotalColor;

        range.Style.Font.Bold = true;

        range.Style.Border.TopBorder =
            XLBorderStyleValues.Medium;

        range.Style.Border.BottomBorder =
            XLBorderStyleValues.Medium;
    }

    private static void ApplyBorders(
        IXLRange range)
    {
        range.Style.Border.OutsideBorder =
            XLBorderStyleValues.Thin;

        range.Style.Border.InsideBorder =
            XLBorderStyleValues.Thin;

        range.Style.Border.OutsideBorderColor =
            XLColor.FromHtml("#AAB2BD");

        range.Style.Border.InsideBorderColor =
            XLColor.FromHtml("#D1D5DB");
    }

    private static void ConfigurePage(
        IXLWorksheet worksheet,
        XLPageOrientation orientation)
    {
        worksheet.PageSetup.PageOrientation =
            orientation;

        worksheet.PageSetup.PaperSize =
            XLPaperSize.A4Paper;

        worksheet.PageSetup.FitToPages(
            pagesWide: 1,
            pagesTall: 0);

        worksheet.PageSetup.Margins.Top = 0.5;
        worksheet.PageSetup.Margins.Bottom = 0.5;
        worksheet.PageSetup.Margins.Left = 0.4;
        worksheet.PageSetup.Margins.Right = 0.4;
    }

    private static string SanitizeFileName(
        string companyName)
    {
        string normalizedName =
            string.IsNullOrWhiteSpace(companyName)
                ? "Empresa"
                : companyName.Trim();

        foreach (char invalidCharacter
                 in Path.GetInvalidFileNameChars())
        {
            normalizedName =
                normalizedName.Replace(
                    invalidCharacter,
                    '_');
        }

        normalizedName =
            normalizedName.Replace(
                ' ',
                '_');

        return normalizedName;
    }
}