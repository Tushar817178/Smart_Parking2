from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.utils import timezone
import math

class CustomUser(AbstractUser):
    ROLE_CHOICES = (('USER','User'),('ADMIN','Admin'))
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='USER')
    def is_admin(self):
        return self.role == 'ADMIN'

class ParkingSlot(models.Model):
    STATUS_CHOICES = (('FREE','Free'),('BOOKED','Booked'))
    LOCATION_CHOICES = (('Delhi','Delhi'),('Noida','Noida'),('Greater Noida','Greater Noida'))
    slot_number = models.CharField(max_length=20)
    location = models.CharField(max_length=20, choices=LOCATION_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='FREE')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        unique_together = ('slot_number','location')
    def __str__(self):
        return f"{self.location} - {self.slot_number}"

class Booking(models.Model):
    STATUS_CHOICES = (('ACTIVE','Active'),('COMPLETED','Completed'),('CANCELLED','Cancelled'))
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    slot = models.ForeignKey(ParkingSlot, on_delete=models.CASCADE)
    start_time = models.DateTimeField(default=timezone.now)

    # New fields:
    reserved_hours = models.PositiveIntegerField(default=1)  # how many hours user reserved
    reserved_end_time = models.DateTimeField(null=True, blank=True)  # computed at booking creation
    vehicle_type = models.CharField(max_length=30, blank=True, null=True)  # e.g., Car, Bike
    vehicle_number = models.CharField(max_length=50, blank=True, null=True)

    end_time = models.DateTimeField(null=True, blank=True)  # actual checkout time
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='ACTIVE')

    # total_amount will be set at booking time and remain fixed
    total_amount = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def calculate_amount_from_reserved(self):
        """
        Billing policy based on the reserved_hours (not actual checkout time):
        - If reserved_hours <= 5 -> ₹10 per hour (round up)
        - If reserved_hours > 5 -> ₹60 per day (24-hour block) (ceil days)
        """
        hours = self.reserved_hours or 0
        if hours <= 5:
            amount = math.ceil(hours) * 10
        else:
            days = math.ceil(hours / 24.0)
            amount = days * 60
        return amount

    def set_reserved_end_time_and_amount(self):
        # set reserved_end_time based on start_time + reserved_hours
        try:
            self.reserved_end_time = self.start_time + timezone.timedelta(hours=int(self.reserved_hours))
        except Exception:
            self.reserved_end_time = None
        self.total_amount = self.calculate_amount_from_reserved()

    def checkout(self):
        """
        When user checks out:
        - record actual end_time (now)
        - set status to COMPLETED
        - free the slot
        - DO NOT change total_amount (it remains fixed from reserved)
        """
        self.end_time = timezone.now()
        self.status = 'COMPLETED'
        # free slot
        try:
            self.slot.status = 'FREE'
            self.slot.save()
        except Exception:
            pass
        self.save()
        return self.total_amount

    def save(self, *args, **kwargs):
        # Ensure reserved_end_time and total_amount are set when booking is first created or reserved_hours changed
        if (not self.reserved_end_time) or (self.total_amount in (None, 0)):
            try:
                self.set_reserved_end_time_and_amount()
            except Exception:
                pass
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Booking #{self.id} - {self.user.username} - {self.slot}"
