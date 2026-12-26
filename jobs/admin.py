from django.contrib import admin
from .models import Category, District, Job, PhoneOTP, Region, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["phone", "full_name", "role", "employer_type", "company_name", "is_phone_verified", "is_staff"]
    list_filter = ["role", "employer_type", "is_phone_verified"]
    search_fields = ["phone", "full_name", "company_name"]


@admin.register(PhoneOTP)
class PhoneOTPAdmin(admin.ModelAdmin):
    list_display = ["phone", "code", "is_used", "expires_at", "created_at"]
    list_filter = ["is_used"]


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ["name", "region"]
    list_filter = ["region"]
    search_fields = ["name"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "job_type", "needed_date", "region", "district", "price_text", "status", "call_clicks"]
    list_filter = ["job_type", "status", "region"]
    search_fields = ["title", "phone", "description"]