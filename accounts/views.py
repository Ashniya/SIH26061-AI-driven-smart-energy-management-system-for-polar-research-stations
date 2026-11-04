"""Accounts views — login, logout, profile."""
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from .forms import PolarGridLoginForm, UserProfileForm
from .models import UserProfile


@require_http_methods(["GET", "POST"])
def login_view(request):
    """Handle user login with POST/redirect/GET pattern."""
    if request.user.is_authenticated:
        return redirect('energy:dashboard')

    if request.method == 'POST':
        form = PolarGridLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            # Create profile if first login
            UserProfile.objects.get_or_create(user=user)
            next_url = request.GET.get('next', '/energy/dashboard/')
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}.')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = PolarGridLoginForm(request)

    return render(request, 'accounts/login.html', {'form': form, 'title': 'Sign In'})


@require_http_methods(["POST"])
def logout_view(request):
    """Handle logout via POST only (CSRF protection)."""
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('accounts:login')


@login_required
@require_http_methods(["GET", "POST"])
def profile_view(request):
    """View and update user profile."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('accounts:profile')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserProfileForm(instance=profile)

    return render(request, 'accounts/profile.html', {
        'form': form,
        'profile': profile,
        'title': 'My Profile',
    })
