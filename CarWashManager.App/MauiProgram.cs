using CarWashManager.App.Core.Behaviors;
using CarWashManager.App.Core.Interfaces;
using CarWashManager.App.Core.Services;
using CarWashManager.App.Data.Repositories;
using CarWashManager.App.Features.Authentication.Services;
using CarWashManager.App.Features.Authentication.ViewModels;
using CarWashManager.App.Features.Authentication.Views;
using CarWashManager.App.Features.Companies.ViewModels;
using CarWashManager.App.Features.Companies.Views;
using CarWashManager.App.Features.WorkRecords.ViewModels;
using CarWashManager.App.Features.WorkRecords.Views;
using CarWashManager.App.Features.Workers.ViewModels;
using CarWashManager.App.Features.Workers.Views;
using CommunityToolkit.Maui;
using Microsoft.Extensions.Logging;

namespace CarWashManager.App;

public static class MauiProgram
{
    public static MauiApp CreateMauiApp()
    {
        MauiAppBuilder builder =
            MauiApp.CreateBuilder();

        NexusPressFeedback.Configure();

        builder
            .UseMauiApp<App>()
            .UseMauiCommunityToolkit()
            .ConfigureFonts(fonts =>
            {
                fonts.AddFont(
                    "OpenSans-Regular.ttf",
                    "OpenSansRegular");

                fonts.AddFont(
                    "OpenSans-Semibold.ttf",
                    "OpenSansSemibold");
            });

#if DEBUG
        builder.Logging.AddDebug();
#endif

        // Servicios generales
        builder.Services.AddSingleton(
            new HttpClient());

        // Autenticación y sesión
        builder.Services.AddSingleton<
            IAuthenticationService,
            FirebaseAuthenticationService>();

        builder.Services.AddSingleton<
            IUserProfileService,
            FirebaseUserProfileService>();

        builder.Services.AddSingleton<
            IUserSession,
            UserSession>();

        builder.Services.AddSingleton<
            ISecureSessionStorage,
            SecureSessionStorage>();

        /*
         * Registra y consulta el último inicio de la
         * cuenta operativa compartida.
         */
        builder.Services.AddSingleton<
            IOperatorSessionService,
            FirebaseOperatorSessionService>();

        // Repositorios
        builder.Services.AddSingleton<
            ICompanyRepository,
            FirebaseCompanyRepository>();

        builder.Services.AddSingleton<
            IWorkerRepository,
            FirebaseWorkerRepository>();

        builder.Services.AddSingleton<
            IWorkRecordRepository,
            FirebaseWorkRecordRepository>();

        // Reportes Excel
        builder.Services.AddSingleton<
            IExcelReportService,
            ExcelReportService>();

        // Resumen compartido de los paneles
        builder.Services.AddSingleton<
            DashboardSummaryService>();

        // Autenticación
        builder.Services.AddTransient<
            LoginViewModel>();

        builder.Services.AddTransient<
            AdminDashboardViewModel>();

        builder.Services.AddTransient<
            OperatorDashboardViewModel>();

        builder.Services.AddTransient<
            LoginPage>();

        // Paneles principales
        builder.Services.AddTransient<
            AdminDashboardPage>();

        builder.Services.AddTransient<
            OperatorDashboardPage>();

        // Empresas
        builder.Services.AddTransient<
            CompaniesViewModel>();

        builder.Services.AddTransient<
            CompaniesPage>();

        // Trabajadores
        builder.Services.AddTransient<
            WorkersViewModel>();

        builder.Services.AddTransient<
            WorkersPage>();

        // Registro inicial de vehículos
        builder.Services.AddTransient<
            WorkRecordFormViewModel>();

        builder.Services.AddTransient<
            WorkRecordFormPage>();

        // Vehículos pendientes de entrega
        builder.Services.AddTransient<
            PendingDeliveriesViewModel>();

        builder.Services.AddTransient<
            PendingDeliveriesPage>();

        // Edición de vehículos pendientes
        builder.Services.AddTransient<
            PendingDeliveryEditViewModel>();

        builder.Services.AddTransient<
            PendingDeliveryEditPage>();

        // Corrección administrativa de registros entregados
        builder.Services.AddTransient<
            DeliveredRecordCorrectionViewModel>();

        builder.Services.AddTransient<
            DeliveredRecordCorrectionPage>();

        // Completar entrega y firma
        builder.Services.AddTransient<
            DeliveryCompletionViewModel>();

        builder.Services.AddTransient<
            DeliveryCompletionPage>();

        // Confirmación posterior a la entrega
        builder.Services.AddTransient<
            DeliveryConfirmationPage>();

        // Historial y reportes
        builder.Services.AddTransient<
            WorkRecordsListViewModel>();

        builder.Services.AddTransient<
            WorkRecordsListPage>();

        return builder.Build();
    }
}