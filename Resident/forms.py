from django import forms

from .models import Resident


class PreferencesField(forms.CharField):
    """Presents the JSON list of preferences as free-text, comma-separated tags.

    Preferences stay a loose list under the hood (each building sets its own
    vocabulary), but users only ever see plain text — never raw JSON like ``[]``.
    """

    def prepare_value(self, value):
        if isinstance(value, list):
            return ', '.join(value)
        return value or ''

    def to_python(self, value):
        value = super().to_python(value)
        if not value:
            return []
        return [tag.strip() for tag in value.split(',') if tag.strip()]


class ResidentForm(forms.ModelForm):
    preferences = PreferencesField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'e.g. No Dairy, Small Portions',
        }),
        help_text='Separate preferences with commas.',
    )

    class Meta:
        model = Resident
        fields = ['firstname', 'lastname', 'roomNum', 'preferences']
        widgets = {
            'firstname': forms.TextInput(attrs={'class': 'form-input'}),
            'lastname': forms.TextInput(attrs={'class': 'form-input'}),
            'roomNum': forms.TextInput(attrs={'class': 'form-input'}),
        }
