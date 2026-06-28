from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm

User = get_user_model()

# Human-readable labels for the roles the account UI can create.
ROLE_LABELS = {
    'manager': 'Manager',
    'cook': 'Cook',
    'employee': 'Employee',
}


class StaffAccountCreateForm(UserCreationForm):
    """Form to create a staff account. The selectable roles are constrained by
    the requester (managers create cooks/employees; admins also create managers).
    """

    role = forms.ChoiceField(widget=forms.Select(attrs={'class': 'form-input'}))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')

    def __init__(self, *args, allowed_roles=None, **kwargs):
        super().__init__(*args, **kwargs)
        roles = allowed_roles or ['employee']
        self.fields['role'].choices = [(r, ROLE_LABELS.get(r, r.capitalize())) for r in roles]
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
