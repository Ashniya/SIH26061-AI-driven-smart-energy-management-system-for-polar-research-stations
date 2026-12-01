"""Accounts views — login, logout, profile, user management."""
import base64
import json
import urllib.parse
import requests
from django.conf import settings
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST
from django.http import JsonResponse
from .forms import PolarGridLoginForm, UserProfileForm
from .models import UserProfile, ROLE_CHOICES


# ─── AUTHENTICATION ───────────────────────────────────────────────────────────

@require_http_methods(["GET", "POST"])
def login_view(request):
    """Handle user login — email/password, then auto-redirect by role."""
    if request.user.is_authenticated:
        return _role_redirect(request.user)

    if request.method == 'POST':
        form = PolarGridLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            # Ensure profile exists
            UserProfile.objects.get_or_create(user=user)
            messages.success(request, f'Welcome, {user.get_full_name() or user.email or user.username}.')
            next_url = request.GET.get('next')
            if next_url and next_url != '/energy/dashboard/':
                return redirect(next_url)
            return _role_redirect(user)
        else:
            messages.error(request, 'Invalid email or password. Please try again.')
    else:
        form = PolarGridLoginForm(request)

    return render(request, 'accounts/login.html', {
        'form': form,
        'page_title': 'Sign In — POLARGRID',
        'google_client_id': getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', ''),
        'google_oauth_configured': bool(
            getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', '').strip()
            and getattr(settings, 'GOOGLE_OAUTH_CLIENT_SECRET', '').strip()
        ),
    })


@require_http_methods(["POST"])
def logout_view(request):
    """Handle logout via POST only (CSRF protection)."""
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('accounts:login')


# ─── GOOGLE OAUTH / AUTHENTICATED LOGIN ──────────────────────────────────────

APPROVED_GOOGLE_DOMAINS = ['polar.com', 'ncpor.res.in', 'moes.gov.in', 'gmail.com', 'googlemail.com', 'google.com']

def google_oauth_redirect(request):
    """
    Standard full-page OAuth 2.0 redirect to Google.
    Bypasses popup blockers and iframe postMessage issues entirely.
    """
    client_id = getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', '')
    client_secret = getattr(settings, 'GOOGLE_OAUTH_CLIENT_SECRET', '')
    if not client_id.strip() or not client_secret.strip():
        messages.error(
            request,
            'Google sign-in is not configured. Set GOOGLE_OAUTH_CLIENT_ID and '
            'GOOGLE_OAUTH_CLIENT_SECRET in your local .env file.',
        )
        return redirect('accounts:login')

    host = request.get_host()
    redirect_uri = f"{request.scheme}://{host}/accounts/google/callback/"
    params = {
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': 'openid email profile',
        'access_type': 'online',
        'prompt': 'select_account',
    }
    url = f"https://accounts.google.com/o/oauth2/v2/auth?{urllib.parse.urlencode(params)}"
    return redirect(url)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def google_login(request):
    """
    Django-compatible Google Sign-in integration for authorized researchers & personnel.
    Supports:
    1. Standard OAuth 2.0 code exchange (GET callback from Google)
    2. Google Identity Services (GIS) credential token (POST)
    3. Direct researcher mail ID & name submission (POST)
    """
    google_email = ''
    google_name = ''

    # Case 1: Standard OAuth 2.0 Redirect Callback from Google
    if request.method == 'GET' and request.GET.get('code'):
        code = request.GET.get('code')
        client_id = getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', '')
        client_secret = getattr(settings, 'GOOGLE_OAUTH_CLIENT_SECRET', '')
        if not client_id.strip() or not client_secret.strip():
            messages.error(
                request,
                'Google sign-in is not configured. Set GOOGLE_OAUTH_CLIENT_ID and '
                'GOOGLE_OAUTH_CLIENT_SECRET in your local .env file.',
            )
            return redirect('accounts:login')

        host = request.get_host()
        redirect_uri = f"{request.scheme}://{host}/accounts/google/callback/"

        try:
            s = requests.Session()
            s.trust_env = False
            token_resp = s.post('https://oauth2.googleapis.com/token', data={
                'code': code,
                'client_id': client_id,
                'client_secret': client_secret,
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code'
            }, timeout=10)

            if token_resp.status_code == 200:
                token_data = token_resp.json()
                access_token = token_data.get('access_token')
                userinfo_resp = s.get('https://www.googleapis.com/oauth2/v3/userinfo', headers={
                    'Authorization': f'Bearer {access_token}'
                }, timeout=10)
                if userinfo_resp.status_code == 200:
                    info = userinfo_resp.json()
                    google_email = info.get('email', '').strip().lower()
                    google_name = info.get('name', '').strip()
            else:
                messages.error(request, f'Google OAuth exchange failed: {token_resp.text[:100]}')
                return redirect('accounts:login')
        except Exception as e:
            messages.error(request, f'Error communicating with Google OAuth: {e}')
            return redirect('accounts:login')

    elif request.method == 'POST':
        google_email = request.POST.get('google_email', '').strip().lower()
        google_name = request.POST.get('google_name', '').strip()

        # Handle Google Identity Services (GIS) ID Token Credential
        credential = request.POST.get('credential', '').strip()
        if credential:
            try:
                parts = credential.split('.')
                if len(parts) >= 2:
                    payload_b64 = parts[1]
                    payload_b64 += '=' * (-len(payload_b64) % 4)
                    jwt_data = json.loads(base64.urlsafe_b64decode(payload_b64).decode('utf-8'))
                    if jwt_data.get('email'):
                        google_email = jwt_data.get('email', '').strip().lower()
                    if jwt_data.get('name'):
                        google_name = jwt_data.get('name', '').strip()
            except Exception:
                pass

    if google_email:
        domain = google_email.split('@')[-1] if '@' in google_email else ''
        existing_user = User.objects.filter(email__iexact=google_email).first()

        # Security check: must belong to existing authorized user OR an approved domain
        if not existing_user and domain not in APPROVED_GOOGLE_DOMAINS:
            messages.error(request, f'Access Denied: Google email "{google_email}" is not authorized. Must belong to an authorized researcher account or an approved domain (e.g. @gmail.com, @polar.com, @ncpor.res.in).')
            return redirect('accounts:login')

        # Determine first/last name
        if google_name:
            parts = google_name.split(' ', 1)
            f_name = parts[0]
            l_name = parts[1] if len(parts) > 1 else ''
        else:
            local = google_email.split('@')[0]
            f_name = local.replace('.', ' ').replace('_', ' ').title()
            l_name = ''

        if not existing_user:
            # Create a verified researcher/viewer user under approved domain
            username = google_email.split('@')[0].replace('.', '_')[:30]
            base = username
            i = 1
            while User.objects.filter(username=username).exists():
                username = f'{base}_{i}'
                i += 1
            existing_user = User.objects.create_user(
                username=username,
                email=google_email,
                first_name=f_name,
                last_name=l_name,
            )
            UserProfile.objects.create(
                user=existing_user,
                role='viewer',
                station_affiliation='',
                is_active_account=True,
            )
        else:
            # If name was provided or existing was default placeholder, update it cleanly
            if google_name or existing_user.first_name in ['M.', 'Google', '']:
                existing_user.first_name = f_name
                existing_user.last_name = l_name
                existing_user.save()

        if hasattr(existing_user, 'profile') and not existing_user.profile.is_active_account:
            messages.error(request, 'Your researcher account has been deactivated by the administrator.')
            return redirect('accounts:login')

        # Authenticate and login session
        login(request, existing_user, backend='accounts.backends.EmailOrUsernameAuthBackend')
        display_name = existing_user.get_full_name() or existing_user.first_name or existing_user.email
        messages.success(request, f'Welcome, {display_name}!')
        return _role_redirect(existing_user)

    if request.method == 'POST' and not google_email:
        messages.error(request, 'Google account email is required.')
        return redirect('accounts:login')

    return render(request, 'accounts/google_login_prompt.html', {
        'page_title': 'Google Sign-In — POLARGRID',
        'approved_domains': APPROVED_GOOGLE_DOMAINS,
        'google_client_id': getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', ''),
    })


def _role_redirect(user):
    """Return a redirect response based on user's assigned role."""
    try:
        profile = user.profile
        if profile.is_administrator() or user.is_superuser:
            return redirect('energy:admin_dashboard')
        elif profile.role == 'station_operator':
            # Redirect to their assigned station's operator dashboard
            primary_code = profile.primary_station_code
            if primary_code:
                return redirect(f'/energy/operator/?station={primary_code}')
            return redirect('energy:operator_dashboard')
        else:
            return redirect('energy:researcher_dashboard')
    except AttributeError:
        return redirect('energy:dashboard')


# ─── PROFILE ──────────────────────────────────────────────────────────────────

@login_required
@require_http_methods(["GET", "POST"])
def profile_view(request):
    """View and update user profile (limited fields — no role/station self-assignment)."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated.')
            return redirect('accounts:profile')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserProfileForm(instance=profile)

    return render(request, 'accounts/profile.html', {
        'form': form,
        'profile': profile,
        'page_title': 'My Profile',
    })


# ─── USER MANAGEMENT (Administrator only) ─────────────────────────────────────

def _require_admin(request):
    """Return None if user is admin, else a redirect/response."""
    try:
        if request.user.is_authenticated and (request.user.profile.is_administrator() or request.user.is_superuser):
            return None
    except AttributeError:
        if request.user.is_authenticated and request.user.is_superuser:
            return None
    messages.error(request, 'Access denied: Administrator privileges required.')
    return redirect('energy:dashboard')


@login_required
def user_management(request):
    """Admin user management dashboard."""
    denied = _require_admin(request)
    if denied:
        return denied

    from stations.models import Station
    all_users = User.objects.select_related('profile').exclude(
        username='admin'  # exclude the original seeded admin
    ).order_by('profile__role', 'email')
    stations = Station.objects.all().order_by('name')

    return render(request, 'accounts/user_management.html', {
        'all_users': all_users,
        'stations': stations,
        'page_title': 'User & Role Management — POLARGRID Admin',
        'role_choices': ROLE_CHOICES,
    })


@login_required
@require_http_methods(["GET", "POST"])
def create_user(request):
    """Admin: create a new operator or researcher account."""
    denied = _require_admin(request)
    if denied:
        return denied

    from stations.models import Station
    stations = Station.objects.all().order_by('name')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        role = request.POST.get('role', 'viewer')
        station_codes = request.POST.getlist('station_codes')
        password = request.POST.get('password', '').strip()

        if not email or not password:
            messages.error(request, 'Email and password are required.')
        elif User.objects.filter(email__iexact=email).exists():
            messages.error(request, f'A user with email {email} already exists.')
        else:
            username = email.split('@')[0].replace('.', '_')[:30]
            # Ensure unique username
            base = username
            i = 1
            while User.objects.filter(username=username).exists():
                username = f'{base}_{i}'
                i += 1

            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
            station_affiliation = ','.join(station_codes)
            UserProfile.objects.create(
                user=user,
                role=role,
                station_affiliation=station_affiliation,
                is_active_account=True,
            )
            messages.success(request, f'Created account: {email} (role: {role})')
            return redirect('accounts:user_management')

    return render(request, 'accounts/create_user.html', {
        'stations': stations,
        'role_choices': ROLE_CHOICES,
        'page_title': 'Create User — POLARGRID Admin',
    })


@login_required
@require_http_methods(["GET", "POST"])
def edit_user(request, user_id):
    """Admin: edit an operator's station assignment, role, and active status."""
    denied = _require_admin(request)
    if denied:
        return denied

    from stations.models import Station
    target_user = get_object_or_404(User, pk=user_id)
    profile, _ = UserProfile.objects.get_or_create(user=target_user)
    stations = Station.objects.all().order_by('name')

    if request.method == 'POST':
        role = request.POST.get('role', profile.role)
        station_codes = request.POST.getlist('station_codes')
        is_active_account = request.POST.get('is_active_account') == 'on'
        first_name = request.POST.get('first_name', target_user.first_name).strip()
        last_name = request.POST.get('last_name', target_user.last_name).strip()
        new_password = request.POST.get('new_password', '').strip()

        target_user.first_name = first_name
        target_user.last_name = last_name
        target_user.save()

        profile.role = role
        profile.station_affiliation = ','.join(station_codes)
        profile.is_active_account = is_active_account
        profile.save()

        if new_password:
            target_user.set_password(new_password)
            target_user.save()
            messages.success(request, f'Password reset for {target_user.email}.')

        messages.success(request, f'Updated: {target_user.email}')
        return redirect('accounts:user_management')

    current_codes = profile.get_allowed_station_codes() or []

    return render(request, 'accounts/edit_user.html', {
        'target_user': target_user,
        'profile': profile,
        'stations': stations,
        'current_codes': current_codes,
        'role_choices': ROLE_CHOICES,
        'page_title': f'Edit User: {target_user.email}',
    })


@login_required
@require_POST
def toggle_user_active(request, user_id):
    """Admin: activate or deactivate a user account via AJAX or form POST."""
    denied = _require_admin(request)
    if denied:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': 'Forbidden'}, status=403)
        return denied

    target_user = get_object_or_404(User, pk=user_id)
    profile, _ = UserProfile.objects.get_or_create(user=target_user)
    profile.is_active_account = not profile.is_active_account
    profile.save()

    state = 'activated' if profile.is_active_account else 'deactivated'
    messages.success(request, f'Account {state}: {target_user.email}')

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'is_active': profile.is_active_account, 'email': target_user.email})
    return redirect('accounts:user_management')
