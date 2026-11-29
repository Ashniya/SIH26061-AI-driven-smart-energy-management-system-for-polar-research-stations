"""Management command: seed all POLARGRID demo user accounts."""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from accounts.models import UserProfile


DEMO_USERS = [
    # Administrator
    {
        'username': 'admin_polar',
        'email': 'admin@polar.com',
        'password': 'admin1234',
        'first_name': 'Admin',
        'last_name': 'POLARGRID',
        'is_staff': True,
        'is_superuser': True,
        'role': 'administrator',
        'station_affiliation': '',  # all stations
        'is_active_account': True,
    },
    # Station Operators
    {
        'username': 'maitri_op',
        'email': 'maitri@polar.com',
        'password': 'maitri1234',
        'first_name': 'K.',
        'last_name': 'Maitri Operator',
        'is_staff': False,
        'is_superuser': False,
        'role': 'station_operator',
        'station_affiliation': 'MAIT',
        'is_active_account': True,
    },
    {
        'username': 'bharati_op',
        'email': 'bharati@polar.com',
        'password': 'bharati1234',
        'first_name': 'P.',
        'last_name': 'Bharati Operator',
        'is_staff': False,
        'is_superuser': False,
        'role': 'station_operator',
        'station_affiliation': 'BHAR',
        'is_active_account': True,
    },
    {
        'username': 'himadri_op',
        'email': 'himadri@polar.com',
        'password': 'himadri1234',
        'first_name': 'R.',
        'last_name': 'Himadri Operator',
        'is_staff': False,
        'is_superuser': False,
        'role': 'station_operator',
        'station_affiliation': 'HIMA',
        'is_active_account': True,
    },
    # Researcher
    {
        'username': 'researcher1',
        'email': 'researcher@polar.com',
        'password': 'research1234',
        'first_name': 'M.',
        'last_name': 'Rao',
        'is_staff': False,
        'is_superuser': False,
        'role': 'viewer',
        'station_affiliation': '',  # can view all
        'is_active_account': True,
    },
]


class Command(BaseCommand):
    help = 'Seed POLARGRID demo accounts (admin@polar.com, maitri/bharati/himadri@polar.com, researcher@polar.com)'

    def handle(self, *args, **options):
        for data in DEMO_USERS:
            user, created = User.objects.update_or_create(
                email=data['email'],
                defaults={
                    'username': data['username'],
                    'first_name': data['first_name'],
                    'last_name': data['last_name'],
                    'is_staff': data['is_staff'],
                    'is_superuser': data['is_superuser'],
                    'is_active': True,
                }
            )
            user.set_password(data['password'])
            user.save()

            profile, _ = UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    'role': data['role'],
                    'station_affiliation': data['station_affiliation'],
                    'is_active_account': data['is_active_account'],
                }
            )

            status = 'Created' if created else 'Updated'
            self.stdout.write(
                self.style.SUCCESS(
                    f"{status}: {data['email']} / role={data['role']} / station={data['station_affiliation'] or 'ALL'}"
                )
            )

        self.stdout.write(self.style.SUCCESS('\nAll demo accounts ready!'))
        self.stdout.write('\nDemo credentials:')
        self.stdout.write('  Admin:    admin@polar.com     / admin1234')
        self.stdout.write('  Maitri:   maitri@polar.com    / maitri1234')
        self.stdout.write('  Bharati:  bharati@polar.com   / bharati1234')
        self.stdout.write('  Himadri:  himadri@polar.com   / himadri1234')
        self.stdout.write('  Research: researcher@polar.com / research1234')
