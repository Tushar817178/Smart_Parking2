from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction, models
from django.http import HttpResponse
from django.template.loader import render_to_string
from .models import ParkingSlot, Booking, CustomUser
from .forms import SignUpForm, ParkingSlotForm, BookingForm
from django.utils import timezone
import io
from xhtml2pdf import pisa
from django.views.decorators.http import require_POST

# Home and auth views (assume SignUpForm exists)
def home(request):
    return render(request, 'parking/home.html')

def signup_view(request):
    from .forms import SignUpForm
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = 'USER'
            user.save()
            login(request, user)
            return redirect('user_dashboard')
    else:
        form = SignUpForm()
    return render(request, 'parking/signup.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            if getattr(user, 'role', 'USER') == 'ADMIN':
                return redirect('admin_dashboard')
            return redirect('user_dashboard')
        else:
            return render(request, 'parking/login.html', {'error':'Invalid credentials'})
    return render(request, 'parking/login.html')

@login_required
def logout_view(request):
    logout(request)
    return redirect('home')

@login_required
def user_dashboard(request):
    location = request.GET.get('location')
    if location:
        slots = ParkingSlot.objects.filter(location=location)
    else:
        slots = ParkingSlot.objects.all()
    my_bookings = Booking.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'parking/user_dashboard.html', {'slots': slots, 'bookings': my_bookings})

@login_required
def admin_dashboard(request):
    if not getattr(request.user, 'role', None) == 'ADMIN':
        return HttpResponse('Forbidden', status=403)
    total_users = CustomUser.objects.filter(role='USER').count()
    total_slots = ParkingSlot.objects.count()
    active_bookings = Booking.objects.filter(status='ACTIVE').count()
    revenue = Booking.objects.filter(status='COMPLETED').aggregate(models.Sum('total_amount'))['total_amount__sum'] or 0
    return render(request, 'parking/admin_dashboard.html', {
        'total_users': total_users,
        'total_slots': total_slots,
        'active_bookings': active_bookings,
        'revenue': revenue
    })

@login_required
def manage_slots(request):
    if not getattr(request.user, 'role', None) == 'ADMIN':
        return HttpResponse('Forbidden', status=403)
    slots = ParkingSlot.objects.all().order_by('location','slot_number')
    return render(request, 'parking/manage_slots.html', {'slots': slots})

@login_required
def add_slot(request):
    if not getattr(request.user, 'role', None) == 'ADMIN':
        return HttpResponse('Forbidden', status=403)
    if request.method == 'POST':
        form = ParkingSlotForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('manage_slots')
    else:
        form = ParkingSlotForm()
    return render(request, 'parking/add_slot.html', {'form': form})

# -------- Booking: book_slot (with form), booking_detail, checkout, generate_bill_pdf (named bill_pdf) --------
@login_required
@transaction.atomic
def book_slot(request, slot_id):
    slot = get_object_or_404(ParkingSlot, pk=slot_id)
    if slot.status != 'FREE':
        return HttpResponse('Slot already booked', status=400)

    if request.method == 'POST':
        form = BookingForm(request.POST)
        if form.is_valid():
            # double-check slot inside transaction
            slot = ParkingSlot.objects.select_for_update().get(pk=slot_id)
            if slot.status != 'FREE':
                return HttpResponse('Slot already booked', status=400)

            booking = form.save(commit=False)
            booking.user = request.user
            booking.slot = slot
            booking.start_time = timezone.now()
            # reserved_hours, vehicle fields are set from form
            booking.set_reserved_end_time_and_amount()  # compute reserved_end_time and total_amount
            booking.status = 'ACTIVE'
            booking.save()

            # mark slot as booked
            slot.status = 'BOOKED'
            slot.save()
            return redirect('booking_detail', booking.id)
    else:
        form = BookingForm()

    return render(request, 'parking/book_slot.html', {'slot': slot, 'form': form})

@login_required
def booking_detail(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    # restrict access: owner or admin can view
    if booking.user != request.user and getattr(request.user, 'role', None) != 'ADMIN':
        return HttpResponse('Forbidden', status=403)
    return render(request, 'parking/booking_detail.html', {'booking': booking})

@login_required
@require_POST
def checkout(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id, user=request.user)
    if booking.status != 'ACTIVE':
        return HttpResponse('Booking not active', status=400)
    amount = booking.checkout()
    return render(request, 'parking/bill.html', {'booking': booking, 'amount': amount})

@login_required
def generate_bill_pdf(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    html = render_to_string('parking/bill_pdf.html', {'booking': booking})
    result = io.BytesIO()
    pdf = pisa.pisaDocument(io.BytesIO(html.encode('UTF-8')), result)
    if not pdf.err:
        response = HttpResponse(result.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="bill_{booking.id}.pdf"'
        return response
    return HttpResponse('Error generating PDF', status=500)

# ------------------ Custom Admin Panel Views ------------------
from django.core.paginator import Paginator
from django.contrib import messages
from django.db.models import Q
from .decorators import admin_required
import csv
from django.http import HttpResponse

@admin_required
def admin_slots_list(request):
    qs = ParkingSlot.objects.all().order_by('location','slot_number')
    q = request.GET.get('q','')
    location = request.GET.get('location','')
    status = request.GET.get('status','')
    if q:
        qs = qs.filter(Q(slot_number__icontains=q) | Q(location__icontains=q))
    if location:
        qs = qs.filter(location=location)
    if status:
        qs = qs.filter(status=status)

    if request.method == 'POST':
        action = request.POST.get('action')
        selected = request.POST.getlist('selected')
        if action == 'delete' and selected:
            ParkingSlot.objects.filter(id__in=selected).delete()
            messages.success(request, "Deleted selected slots.")
            return redirect('admin_slots_list')
        if action == 'mark_free' and selected:
            ParkingSlot.objects.filter(id__in=selected).update(status='FREE')
            messages.success(request, "Marked selected slots free.")
            return redirect('admin_slots_list')

    paginator = Paginator(qs, 15)
    slots = paginator.get_page(request.GET.get('page'))
    return render(request, 'parking/admin/slots_list.html', {'slots': slots, 'q': q, 'location': location, 'status': status})

@admin_required
def admin_slot_add(request):
    if request.method == 'POST':
        form = ParkingSlotForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Slot added.")
            return redirect('admin_slots_list')
    else:
        form = ParkingSlotForm()
    return render(request, 'parking/admin/slot_form.html', {'form': form, 'title': 'Add Slot'})

@admin_required
def admin_slot_edit(request, slot_id):
    slot = get_object_or_404(ParkingSlot, pk=slot_id)
    if request.method == 'POST':
        form = ParkingSlotForm(request.POST, instance=slot)
        if form.is_valid():
            form.save()
            messages.success(request, "Slot updated.")
            return redirect('admin_slots_list')
    else:
        form = ParkingSlotForm(instance=slot)
    return render(request, 'parking/admin/slot_form.html', {'form': form, 'title': 'Edit Slot', 'slot': slot})

@admin_required
def admin_slot_delete(request, slot_id):
    slot = get_object_or_404(ParkingSlot, pk=slot_id)
    if request.method == 'POST':
        slot.delete()
        messages.success(request, "Slot deleted.")
        return redirect('admin_slots_list')
    return render(request, 'parking/admin/confirm_delete.html', {'object': slot, 'type': 'slot'})

# Bookings admin
@admin_required
def admin_bookings_list(request):
    qs = Booking.objects.select_related('user','slot').all().order_by('-created_at')
    q = request.GET.get('q','')
    status = request.GET.get('status','')
    if q:
        qs = qs.filter(Q(user__username__icontains=q) | Q(slot__slot_number__icontains=q))
    if status:
        qs = qs.filter(status=status)

    if request.method == 'POST':
        action = request.POST.get('action')
        selected = request.POST.getlist('selected')
        if action == 'export_csv' and selected:
            return export_bookings_csv(ids=selected)
        if action == 'delete' and selected:
            Booking.objects.filter(id__in=selected).delete()
            messages.success(request, "Deleted selected bookings.")
            return redirect('admin_bookings_list')

    paginator = Paginator(qs, 20)
    bookings = paginator.get_page(request.GET.get('page'))
    return render(request, 'parking/admin/bookings_list.html', {'bookings': bookings, 'q': q, 'status': status})

@admin_required
def admin_booking_edit(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id)
    if request.method == 'POST':
        # allow admin to edit booking fields (simple)
        form = BookingForm(request.POST, instance=booking)
        if form.is_valid():
            form.save()
            messages.success(request, "Booking updated.")
            return redirect('admin_bookings_list')
    else:
        form = BookingForm(instance=booking)
    return render(request, 'parking/admin/booking_form.html', {'form': form, 'booking': booking})

# Users admin
@admin_required
def admin_users_list(request):
    qs = CustomUser.objects.all().order_by('username')
    q = request.GET.get('q','')
    role = request.GET.get('role','')
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q))
    if role:
        qs = qs.filter(role=role)

    if request.method == 'POST':
        action = request.POST.get('action')
        selected = request.POST.getlist('selected')
        if action == 'make_admin' and selected:
            CustomUser.objects.filter(id__in=selected).update(role='ADMIN', is_staff=True)
            messages.success(request, "Selected users promoted to ADMIN.")
            return redirect('admin_users_list')
        if action == 'make_user' and selected:
            CustomUser.objects.filter(id__in=selected).update(role='USER')
            messages.success(request, "Selected users demoted to USER.")
            return redirect('admin_users_list')
        if action == 'delete' and selected:
            CustomUser.objects.filter(id__in=selected).delete()
            messages.success(request, "Deleted selected users.")
            return redirect('admin_users_list')

    paginator = Paginator(qs, 20)
    users = paginator.get_page(request.GET.get('page'))
    return render(request, 'parking/admin/users_list.html', {'users': users, 'q': q, 'role': role})

@admin_required
def admin_user_edit(request, user_id):
    user = get_object_or_404(CustomUser, pk=user_id)
    if request.method == 'POST':
        # simple edit form using BookingForm is not right, but keep minimal
        from .forms import UserAdminForm
        form = UserAdminForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "User updated.")
            return redirect('admin_users_list')
    else:
        from .forms import UserAdminForm
        form = UserAdminForm(instance=user)
    return render(request, 'parking/admin/user_form.html', {'form': form, 'user': user})

def export_bookings_csv(ids=None):
    qs = Booking.objects.select_related('user','slot').all()
    if ids:
        qs = qs.filter(id__in=ids)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="bookings_export.csv"'
    writer = csv.writer(response)
    writer.writerow(['id','user','slot','start_time','end_time','status','amount'])
    for b in qs:
        writer.writerow([b.id, b.user.username, str(b.slot), b.start_time, b.end_time, b.status, b.total_amount])
    return response

# ------------------ End admin panel views ------------------
