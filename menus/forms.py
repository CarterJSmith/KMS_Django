from django import forms

from .models import Menu, MenuItem


class MenuForm(forms.ModelForm):
    class Meta:
        model = Menu
        fields = ['name', 'is_static', 'start_date', 'end_date']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input'}),
            'start_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-input', 'type': 'date'}),
        }

    def clean(self):
        cleaned = super().clean()
        is_static = cleaned.get('is_static')
        start_date = cleaned.get('start_date')
        end_date = cleaned.get('end_date')
        if not is_static:
            if not start_date or not end_date:
                raise forms.ValidationError('Start date and end date are required for non-static menus.')
            if start_date > end_date:
                raise forms.ValidationError('End date must be after start date.')
        return cleaned


class MenuItemForm(forms.ModelForm):
    class Meta:
        model = MenuItem
        fields = ['name', 'meal_type', 'description', 'price']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input'}),
            'meal_type': forms.Select(attrs={'class': 'form-input'}),
            'description': forms.TextInput(attrs={'class': 'form-input'}),
            'price': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
        }
