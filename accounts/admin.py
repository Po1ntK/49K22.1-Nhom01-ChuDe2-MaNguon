from django.contrib import admin
from .models import Users


class UsersAdmin(admin.ModelAdmin):

    list_display = ("username", "email", "phone", "is_active")
    search_fields = ("username", "email", "phone")
    change_list_template = "admin/accounts/users/change_list.html"