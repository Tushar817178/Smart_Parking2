from django import forms
from .models import ParkingSlot, Booking, CustomUser
# signup form for user registration
from django.contrib.auth.forms import UserCreationForm

class SignUpForm(UserCreationForm):
    class Meta:
        model = CustomUser
        fields = ('username', 'email', 'password1', 'password2')


VEHICLE_CHOICES = [
    ('Car', 'Car'),
    ('Bike', 'Bike'),
    ('Truck', 'Truck'),
    ('Other', 'Other'),
]

class ParkingSlotForm(forms.ModelForm):
    class Meta:
        model = ParkingSlot
        fields = ['slot_number','location','status']
        widgets = {
            'slot_number': forms.TextInput(attrs={'class':'form-control'}),
            'location': forms.Select(attrs={'class':'form-control'}),
            'status': forms.Select(attrs={'class':'form-control'}),
        }

class BookingForm(forms.ModelForm):
    vehicle_type = forms.ChoiceField(choices=VEHICLE_CHOICES, required=True, widget=forms.Select(attrs={'class':'form-control'}))
    vehicle_number = forms.CharField(max_length=50, required=True, widget=forms.TextInput(attrs={'class':'form-control','placeholder':'DL1AB1234'}))
    reserved_hours = forms.IntegerField(min_value=1, max_value=240, required=True, widget=forms.NumberInput(attrs={'class':'form-control'}), initial=1)

    class Meta:
        model = Booking
        fields = ['vehicle_type', 'vehicle_number', 'reserved_hours']

class BookingAdminForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ['user','slot','start_time','end_time','status','total_amount']
        widgets = {
            'user': forms.Select(attrs={'class':'form-control'}),
            'slot': forms.Select(attrs={'class':'form-control'}),
            'start_time': forms.DateTimeInput(attrs={'class':'form-control','type':'datetime-local'}),
            'end_time': forms.DateTimeInput(attrs={'class':'form-control','type':'datetime-local'}),
            'status': forms.Select(attrs={'class':'form-control'}),
            'total_amount': forms.NumberInput(attrs={'class':'form-control'}),
        }

class UserAdminForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ['username','email','role','is_active']
        widgets = {
            'username': forms.TextInput(attrs={'class':'form-control'}),
            'email': forms.EmailInput(attrs={'class':'form-control'}),
            'role': forms.Select(attrs={'class':'form-control'}),
        }
