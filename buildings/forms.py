from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm

User = get_user_model()

# Roles a manager is allowed to create. Managers cannot create other managers
# or superusers through this UI.
ROLE_CHOICES = [
    ('employee', 'Employee'),
    ('cook', 'Cook'),
]


class StaffAccountCreateForm(UserCreationForm):
    """Manager-facing form to create a cook or employee account."""

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-input'}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Django >= 5.1 adds a "usable_password" toggle; managers always set a
        # real password here, so hide it.
        self.fields.pop('usable_password', None)
        self.fields['first_name'].required = True
        self.fields['email'].required = False
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-input')


class StaffPasswordResetForm(SetPasswordForm):
    """Manager-facing form to set a new password for an existing account."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-input')
