from django import forms

from .models import DeliveryLocation, WellnessCheck

from .reports import MEAL_ORDER, MEAL_LABELS


class DeliveryLocationForm(forms.ModelForm):
    class Meta:
        model = DeliveryLocation
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input'}),
        }


def _time_field(label):
    return forms.TimeField(
        label=label,
        widget=forms.TimeInput(
            attrs={'type': 'time', 'class': 'form-input'},
            format='%H:%M',
        ),
        input_formats=['%H:%M', '%H:%M:%S'],
    )


class MealWindowsForm(forms.Form):
    """Start/end serving times for the three meals, used by the Reports
    tracker to decide when a meal's cutoff has passed."""

    breakfast_start = _time_field('Breakfast start')
    breakfast_end = _time_field('Breakfast end')
    lunch_start = _time_field('Lunch start')
    lunch_end = _time_field('Lunch end')
    dinner_start = _time_field('Dinner start')
    dinner_end = _time_field('Dinner end')

    def clean(self):
        cleaned = super().clean()
        for meal in MEAL_ORDER:
            start = cleaned.get(f'{meal}_start')
            end = cleaned.get(f'{meal}_end')
            if start and end and start >= end:
                self.add_error(
                    f'{meal}_end',
                    f'{MEAL_LABELS[meal]} end time must be after its start time.',
                )
        return cleaned


class WellnessCheckForm(forms.Form):
    """Records that a staff member checked on a resident who missed a meal.

    meal_type and date come from the report row (hidden), so one form template
    serves every red row.
    """
    meal_type = forms.ChoiceField(
        choices=[(m, m) for m in MEAL_ORDER],
        widget=forms.HiddenInput,
    )
    date = forms.DateField(widget=forms.HiddenInput)
    outcome = forms.ChoiceField(
        choices=WellnessCheck.Outcome.choices,
        initial=WellnessCheck.Outcome.OK,
        widget=forms.RadioSelect,
    )
    note = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-input',
            'rows': 2,
            'placeholder': "Why didn't they eat? What did you observe?",
        }),
    )
