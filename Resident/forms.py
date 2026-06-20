from django import forms

from .models import Resident


class ResidentForm(forms.ModelForm):
    class Meta:
        model = Resident
        fields = ['firstname', 'lastname', 'roomNum', 'preferences']
        widgets = {
            'firstname': forms.TextInput(attrs={'class': 'form-input'}),
            'lastname': forms.TextInput(attrs={'class': 'form-input'}),
            'roomNum': forms.TextInput(attrs={'class': 'form-input'}),
        }
