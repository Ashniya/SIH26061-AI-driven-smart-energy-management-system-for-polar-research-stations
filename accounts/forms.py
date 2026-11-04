"""Accounts forms."""
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from .models import UserProfile


class PolarGridLoginForm(AuthenticationForm):
    """Styled login form for POLARGRID."""
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Username',
            'autofocus': True,
        }),
        label='Username'
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password',
        }),
        label='Password'
    )


class UserProfileForm(forms.ModelForm):
    """Form for updating user profile."""
    class Meta:
        model = UserProfile
        fields = ['station_affiliation', 'receive_alert_emails']
        widgets = {
            'station_affiliation': forms.TextInput(attrs={'class': 'form-control'}),
            'receive_alert_emails': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
