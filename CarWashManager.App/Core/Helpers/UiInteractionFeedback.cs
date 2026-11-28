using System.Runtime.CompilerServices;
using CommunityToolkit.Maui.Behaviors;
using Microsoft.Maui;
using Microsoft.Maui.Controls;
using Microsoft.Maui.Devices;

namespace CarWashManager.App.Core.Helpers;

public static class UiInteractionFeedback
{
    private static readonly ConditionalWeakTable<
        VisualElement,
        SemaphoreSlim> AnimationLocks = new();

    public static void EnableForPage(
        ContentPage page)
    {
        ArgumentNullException.ThrowIfNull(
            page);

        IReadOnlyList<IVisualTreeElement> descendants =
            page.GetVisualTreeDescendants();

        foreach (VisualElement visualElement
                 in descendants.OfType<VisualElement>())
        {
            if (!IsInteractiveElement(
                    visualElement))
            {
                continue;
            }

            bool alreadyEnabled =
                visualElement.Behaviors
                    .OfType<TouchBehavior>()
                    .Any();

            if (alreadyEnabled)
            {
                continue;
            }

            visualElement.Behaviors.Add(
                CreateTouchBehavior());
        }
    }

    public static async Task PlayAsync(
        object? sender,
        double pressedScale = 0.96,
        double pressedOpacity = 0.84)
    {
        VisualElement? visualElement =
            ResolveVisualElement(
                sender);

        if (visualElement is null
            || !visualElement.IsEnabled)
        {
            return;
        }

        /*
         * Cuando TouchBehavior ya está instalado,
         * la animación sucede mientras el dedo está presionando.
         * Aquí solamente agregamos la respuesta háptica.
         */
        if (visualElement.Behaviors
            .OfType<TouchBehavior>()
            .Any())
        {
            PlayHapticFeedback();
            return;
        }

        SemaphoreSlim animationLock =
            AnimationLocks.GetValue(
                visualElement,
                _ => new SemaphoreSlim(1, 1));

        bool acquired =
            await animationLock.WaitAsync(0);

        if (!acquired)
        {
            return;
        }

        double originalScale =
            visualElement.Scale <= 0
                ? 1
                : visualElement.Scale;

        double originalOpacity =
            visualElement.Opacity;

        double originalTranslationX =
            visualElement.TranslationX;

        double originalTranslationY =
            visualElement.TranslationY;

        double safePressedScale =
            Math.Clamp(
                pressedScale,
                0.90,
                1);

        double safePressedOpacity =
            Math.Clamp(
                pressedOpacity,
                0.55,
                1);

        try
        {
            PlayHapticFeedback();

            await Task.WhenAll(
                visualElement.ScaleToAsync(
                    originalScale
                    * safePressedScale,
                    55,
                    Easing.CubicOut),

                visualElement.FadeToAsync(
                    safePressedOpacity,
                    55,
                    Easing.CubicOut),

                visualElement.TranslateToAsync(
                    originalTranslationX,
                    originalTranslationY + 1.5,
                    55,
                    Easing.CubicOut));

            await Task.WhenAll(
                visualElement.ScaleToAsync(
                    originalScale,
                    90,
                    Easing.CubicOut),

                visualElement.FadeToAsync(
                    originalOpacity,
                    90,
                    Easing.CubicOut),

                visualElement.TranslateToAsync(
                    originalTranslationX,
                    originalTranslationY,
                    90,
                    Easing.CubicOut));
        }
        catch
        {
            RestoreVisualState(
                visualElement,
                originalScale,
                originalOpacity,
                originalTranslationX,
                originalTranslationY);
        }
        finally
        {
            RestoreVisualState(
                visualElement,
                originalScale,
                originalOpacity,
                originalTranslationX,
                originalTranslationY);

            animationLock.Release();
        }
    }

    public static void PlayHapticFeedback()
    {
        try
        {
            HapticFeedback.Default.Perform(
                HapticFeedbackType.Click);
        }
        catch
        {
            /*
             * Algunos emuladores, computadores o dispositivos
             * pueden no ofrecer respuesta háptica.
             */
        }
    }

    private static TouchBehavior CreateTouchBehavior()
    {
        return new TouchBehavior
        {
            IsEnabled = true,

            DefaultScale = 1,
            DefaultOpacity = 1,
            DefaultTranslationY = 0,

            PressedScale = 0.97,
            PressedOpacity = 0.82,
            PressedTranslationY = 1.5,

            PressedAnimationDuration = 55,
            DefaultAnimationDuration = 105,

            PressedAnimationEasing =
                Easing.CubicOut,

            DefaultAnimationEasing =
                Easing.CubicOut,

            ShouldMakeChildrenInputTransparent =
                true
        };
    }

    private static bool IsInteractiveElement(
        VisualElement visualElement)
    {
        if (visualElement is Button
            || visualElement is ImageButton)
        {
            return true;
        }

        if (visualElement is not View view)
        {
            return false;
        }

        return view.GestureRecognizers
            .OfType<TapGestureRecognizer>()
            .Any();
    }

    private static VisualElement? ResolveVisualElement(
        object? sender)
    {
        if (sender is VisualElement visualElement)
        {
            return visualElement;
        }

        if (sender is not Element element)
        {
            return null;
        }

        Element? currentElement =
            element;

        while (currentElement is not null)
        {
            if (currentElement
                is VisualElement currentVisualElement)
            {
                return currentVisualElement;
            }

            currentElement =
                currentElement.Parent;
        }

        return null;
    }

    private static void RestoreVisualState(
        VisualElement visualElement,
        double scale,
        double opacity,
        double translationX,
        double translationY)
    {
        visualElement.Scale =
            scale;

        visualElement.Opacity =
            opacity;

        visualElement.TranslationX =
            translationX;

        visualElement.TranslationY =
            translationY;
    }
}