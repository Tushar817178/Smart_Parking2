from django.contrib import admin
from .models import CustomUser, ParkingSlot, Booking
from django.contrib.auth.admin import UserAdmin
@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('Role', {'fields': ('role',)}),)

@admin.register(ParkingSlot)
class ParkingSlotAdmin(admin.ModelAdmin):
    list_display = ('slot_number','location','status')

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('id','user','slot','start_time','end_time','status','total_amount')
