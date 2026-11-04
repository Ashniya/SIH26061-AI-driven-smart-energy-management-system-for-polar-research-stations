"""alerts/admin.py"""
from django.contrib import admin
from .models import Alert


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ('pk', 'station', 'severity', 'category', 'title', 'is_active', 'raised_at')
    list_filter = ('severity', 'category', 'is_active', 'station')
    search_fields = ('title', 'message', 'station__code')
    readonly_fields = ('raised_at', 'resolved_at')
    actions = ['resolve_selected']

    def resolve_selected(self, request, queryset):
        for alert in queryset:
            alert.resolve(user=request.user)
        self.message_user(request, f'{queryset.count()} alert(s) resolved.')
    resolve_selected.short_description = 'Resolve selected alerts'
