using CommunityToolkit.Maui.Behaviors;
using Microsoft.Maui.Controls;
using Microsoft.Maui.Devices;

namespace CarWashManager.App.Core.Behaviors;

public static class ModernTouch
{
    public static readonly BindableProperty IsEnabledProperty =
        BindableProperty.CreateAttached(
            "IsEnabled",
            typeof(bool),
            typeof(ModernTouch),
            false,
            propertyChanged: OnIsEnabledChanged);

    public static readonly BindableProperty PressedScaleProperty =
        BindableProperty.CreateAttached(
            "PressedScale",
            typeof(double),
            typeof(ModernTouch),
            0.96,
            propertyChanged: OnInteractionPropertyChanged);

    public static readonly BindableProperty PressedOpacityProperty =
        BindableProperty.CreateAttached(
            "PressedOpacity",
            typeof(double),
            typeof(ModernTouch),
            0.84,
            propertyChanged: OnInteractionPropertyChanged);

    public static readonly BindableProperty PressedAnimationDurationProperty =
        BindableProperty.CreateAttached(
            "PressedAnimationDuration",
            typeof(int),
            typeof(ModernTouch),
            70,
            propertyChanged: OnInteractionPropertyChanged);

    public static readonly BindableProperty DefaultAnimationDurationProperty =
        BindableProperty.CreateAttached(
            "DefaultAnimationDuration",
            typeof(int),
            typeof(ModernTouch),
            110,
            propertyChanged: OnInteractionPropertyChanged);

    public static readonly BindableProperty HapticEnabledProperty =
        BindableProperty.CreateAttached(
            "HapticEnabled",
            typeof(bool),
            typeof(ModernTouch),
            true,
            propertyChanged: OnHapticPropertyChanged);

    private static readonly BindableProperty AppliedTouchBehaviorProperty =
        BindableProperty.CreateAttached(
            "AppliedTouchBehavior",
            typeof(TouchBehavior),
            typeof(ModernTouch),
            null);

    private static readonly BindableProperty HapticTapGestureRecognizerProperty =
        BindableProperty.CreateAttached(
            "HapticTapGestureRecognizer",
            typeof(TapGestureRecognizer),
            typeof(ModernTouch),
            null);

    private static readonly BindableProperty ButtonHapticSubscribedProperty =
        BindableProperty.CreateAttached(
            "ButtonHapticSubscribed",
            typeof(bool),
            typeof(ModernTouch),
            false);

    public static bool GetIsEnabled(
        BindableObject view)
    {
        return (bool)view.GetValue(
            IsEnabledProperty);
    }

    public static void SetIsEnabled(
        BindableObject view,
        bool value)
    {
        view.SetValue(
            IsEnabledProperty,
            value);
    }

    public static double GetPressedScale(
        BindableObject view)
    {
        return (double)view.GetValue(
            PressedScaleProperty);
    }

    public static void SetPressedScale(
        BindableObject view,
        double value)
    {
        view.SetValue(
            PressedScaleProperty,
            value);
    }

    public static double GetPressedOpacity(
        BindableObject view)
    {
        return (double)view.GetValue(
            PressedOpacityProperty);
    }

    public static void SetPressedOpacity(
        BindableObject view,
        double value)
    {
        view.SetValue(
            PressedOpacityProperty,
            value);
    }

    public static int GetPressedAnimationDuration(
        BindableObject view)
    {
        return (int)view.GetValue(
            PressedAnimationDurationProperty);
    }

    public static void SetPressedAnimationDuration(
        BindableObject view,
        int value)
    {
        view.SetValue(
            PressedAnimationDurationProperty,
            value);
    }

    public static int GetDefaultAnimationDuration(
        BindableObject view)
    {
        return (int)view.GetValue(
            DefaultAnimationDurationProperty);
    }

    public static void SetDefaultAnimationDuration(
        BindableObject view,
        int value)
    {
        view.SetValue(
            DefaultAnimationDurationProperty,
            value);
    }

    public static bool GetHapticEnabled(
        BindableObject view)
    {
        return (bool)view.GetValue(
            HapticEnabledProperty);
    }

    public static void SetHapticEnabled(
        BindableObject view,
        bool value)
    {
        view.SetValue(
            HapticEnabledProperty,
            value);
    }

    private static TouchBehavior? GetAppliedTouchBehavior(
        BindableObject view)
    {
        return (TouchBehavior?)view.GetValue(
            AppliedTouchBehaviorProperty);
    }

    private static void SetAppliedTouchBehavior(
        BindableObject view,
        TouchBehavior? value)
    {
        view.SetValue(
            AppliedTouchBehaviorProperty,
            value);
    }

    private static TapGestureRecognizer? GetHapticTapGestureRecognizer(
        BindableObject view)
    {
        return (TapGestureRecognizer?)view.GetValue(
            HapticTapGestureRecognizerProperty);
    }

    private static void SetHapticTapGestureRecognizer(
        BindableObject view,
        TapGestureRecognizer? value)
    {
        view.SetValue(
            HapticTapGestureRecognizerProperty,
            value);
    }

    private static bool GetButtonHapticSubscribed(
        BindableObject view)
    {
        return (bool)view.GetValue(
            ButtonHapticSubscribedProperty);
    }

    private static void SetButtonHapticSubscribed(
        BindableObject view,
        bool value)
    {
        view.SetValue(
            ButtonHapticSubscribedProperty,
            value);
    }

    private static void OnIsEnabledChanged(
        BindableObject bindable,
        object oldValue,
        object newValue)
    {
        if (bindable is not VisualElement visualElement)
        {
            return;
        }

        bool isEnabled =
            (bool)newValue;

        if (isEnabled)
        {
            ApplyTouchBehavior(
                visualElement);

            ApplyHapticFeedback(
                visualElement);
        }
        else
        {
            RemoveTouchBehavior(
                visualElement);

            RemoveHapticFeedback(
                visualElement);
        }
    }

    private static void OnInteractionPropertyChanged(
        BindableObject bindable,
        object oldValue,
        object newValue)
    {
        if (bindable is VisualElement visualElement
            && GetIsEnabled(
                visualElement))
        {
            ApplyTouchBehavior(
                visualElement);
        }
    }

    private static void OnHapticPropertyChanged(
        BindableObject bindable,
        object oldValue,
        object newValue)
    {
        if (bindable is not VisualElement visualElement
            || !GetIsEnabled(
                visualElement))
        {
            return;
        }

        bool hapticEnabled =
            (bool)newValue;

        if (hapticEnabled)
        {
            ApplyHapticFeedback(
                visualElement);
        }
        else
        {
            RemoveHapticFeedback(
                visualElement);
        }
    }

    private static void ApplyTouchBehavior(
        VisualElement visualElement)
    {
        TouchBehavior? behavior =
            GetAppliedTouchBehavior(
                visualElement);

        if (behavior is null)
        {
            behavior =
                new TouchBehavior();

            visualElement.Behaviors.Add(
                behavior);

            SetAppliedTouchBehavior(
                visualElement,
                behavior);
        }

        behavior.PressedScale =
            GetPressedScale(
                visualElement);

        behavior.PressedOpacity =
            GetPressedOpacity(
                visualElement);

        behavior.PressedAnimationDuration =
            GetPressedAnimationDuration(
                visualElement);

        behavior.DefaultAnimationDuration =
            GetDefaultAnimationDuration(
                visualElement);
    }

    private static void RemoveTouchBehavior(
        VisualElement visualElement)
    {
        TouchBehavior? behavior =
            GetAppliedTouchBehavior(
                visualElement);

        if (behavior is not null)
        {
            visualElement.Behaviors.Remove(
                behavior);

            SetAppliedTouchBehavior(
                visualElement,
                null);
        }
    }

    private static void ApplyHapticFeedback(
        VisualElement visualElement)
    {
        if (!GetHapticEnabled(
                visualElement))
        {
            return;
        }

        if (visualElement is Button button)
        {
            if (!GetButtonHapticSubscribed(
                    button))
            {
                button.Pressed +=
                    OnButtonPressed;

                SetButtonHapticSubscribed(
                    button,
                    true);
            }

            return;
        }

        if (visualElement is View view)
        {
            TapGestureRecognizer? existingRecognizer =
                GetHapticTapGestureRecognizer(
                    view);

            if (existingRecognizer is not null)
            {
                return;
            }

            TapGestureRecognizer recognizer =
                new();

            recognizer.Tapped +=
                (_, _) => TryPlayHapticFeedback();

            view.GestureRecognizers.Add(
                recognizer);

            SetHapticTapGestureRecognizer(
                view,
                recognizer);
        }
    }

    private static void RemoveHapticFeedback(
        VisualElement visualElement)
    {
        if (visualElement is Button button
            && GetButtonHapticSubscribed(
                button))
        {
            button.Pressed -=
                OnButtonPressed;

            SetButtonHapticSubscribed(
                button,
                false);
        }

        if (visualElement is View view)
        {
            TapGestureRecognizer? recognizer =
                GetHapticTapGestureRecognizer(
                    view);

            if (recognizer is not null)
            {
                view.GestureRecognizers.Remove(
                    recognizer);

                SetHapticTapGestureRecognizer(
                    view,
                    null);
            }
        }
    }

    private static void OnButtonPressed(
        object? sender,
        EventArgs e)
    {
        TryPlayHapticFeedback();
    }

    private static void TryPlayHapticFeedback()
    {
        try
        {
            HapticFeedback.Default.Perform(
                HapticFeedbackType.Click);
        }
        catch
        {
            // Algunos emuladores o dispositivos pueden no soportar vibración háptica.
        }
    }
}