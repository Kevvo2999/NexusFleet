using CarWashManager.App.Features.Authentication.Views;
using Microsoft.Extensions.DependencyInjection;

namespace CarWashManager.App;

public partial class App : Application
{
    private readonly IServiceProvider _serviceProvider;

    public App(IServiceProvider serviceProvider)
    {
        /*
         * Primero se cargan App.xaml, Colors.xaml
         * y Styles.xaml.
         */
        InitializeComponent();

        _serviceProvider =
            serviceProvider
            ?? throw new ArgumentNullException(
                nameof(serviceProvider));
    }

    protected override Window CreateWindow(
        IActivationState? activationState)
    {
        /*
         * LoginPage se crea después de que los recursos
         * globales ya fueron cargados.
         */
        LoginPage loginPage =
            _serviceProvider
                .GetRequiredService<LoginPage>();

        NavigationPage navigationPage =
            new(loginPage);

        return new Window(navigationPage);
    }
}