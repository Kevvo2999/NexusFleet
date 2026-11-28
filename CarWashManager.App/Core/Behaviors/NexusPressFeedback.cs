using CommunityToolkit.Maui.Behaviors;
using Microsoft.Maui.Controls;
using Microsoft.Maui.Handlers;

namespace CarWashManager.App.Core.Behaviors;

/// <summary>
/// Añade una respuesta visual uniforme a todos los botones y a todas las vistas
/// que funcionan mediante un TapGestureRecognizer.
/// </summary>
public static class NexusPressFeedback
{
    private const string ViewMappingKey =
        $"{nameof(NexusPressFeedback)}.View";

    private const string ButtonMappingKey =
        $"{nameof(NexusPressFeedback)}.Button";

    private static bool _isConfigured;

    /// <summary>
    /// Registra el sistema global de respuesta táctil una sola vez.
    /// </summary>
    public static void Configure()
    {
        if (_isConfigured)
        {
            return;
        }

        _isConfigured = true;

        // Cubre Border, Grid, layouts, imágenes y cualquier otra vista
        // que navegue o ejecute una acción mediante TapGestureRecognizer.
        ViewHandler.ViewMapper.AppendToMapping(
            ViewMappingKey,
            static (_, virtualView) =>
            {
                if (virtualView is View view)
                {
                    PrepareView(view);
                }
            });

        // Se registra también en ButtonHandler para garantizar que todos los
        // botones reciban el efecto, independientemente de su estilo o página.
        ButtonHandler.Mapper.AppendToMapping(
            ButtonMappingKey,
            static (_, virtualView) =>
            {
                if (virtualView is View view)
                {
                    PrepareView(view);
                }
            });
    }

    private static void PrepareView(View view)
    {
        // En una recreación del handler la vista puede encontrarse ya cargada.
        if (view.IsLoaded)
        {
            AttachIfInteractive(view);
            return;
        }

        // Los GestureRecognizers declarados en XAML normalmente ya se
        // encuentran disponibles en este punto.
        AttachIfInteractive(view);

        // La comprobación al cargar cubre controles creados por plantillas,
        // CollectionView y contenido agregado dinámicamente.
        view.Loaded -= OnViewLoaded;
        view.Loaded += OnViewLoaded;
    }

    private static void OnViewLoaded(object? sender, EventArgs e)
    {
        if (sender is not View view)
        {
            return;
        }

        view.Loaded -= OnViewLoaded;
        AttachIfInteractive(view);
    }

    private static void AttachIfInteractive(View view)
    {
        if (!IsInteractive(view) ||
            view.Behaviors.OfType<NexusTouchBehavior>().Any())
        {
            return;
        }

        // Cada control recibe su propia instancia.
        view.Behaviors.Add(
            new NexusTouchBehavior());
    }

    private static bool IsInteractive(View view)
    {
        return view is Button ||
               view.GestureRecognizers.Any(
                   gesture => gesture is TapGestureRecognizer);
    }

    /// <summary>
    /// Movimiento corto y sobrio que confirma la presión sin retrasar la acción.
    /// </summary>
    private sealed class NexusTouchBehavior : TouchBehavior
    {
        public NexusTouchBehavior()
        {
            // Regreso al estado normal.
            DefaultAnimationDuration = 110;
            DefaultAnimationEasing = Easing.CubicOut;
            DefaultOpacity = 1;
            DefaultScale = 1;

            // Estado mientras el usuario mantiene presionado.
            PressedAnimationDuration = 70;
            PressedAnimationEasing = Easing.CubicInOut;
            PressedOpacity = 0.86;
            PressedScale = 0.965;

            // Respuesta al pasar el cursor en Windows.
            HoveredAnimationDuration = 100;
            HoveredAnimationEasing = Easing.CubicOut;
            HoveredOpacity = 0.97;
            HoveredScale = 1.008;

            // Libera la presión si el usuario comienza a desplazar una lista.
            DisallowTouchThreshold = 10;
        }
    }
}