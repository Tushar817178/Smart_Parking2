from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('user/dashboard/', views.user_dashboard, name='user_dashboard'),
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path('dashboard/admin/slots/', views.admin_slots_list, name='admin_slots_list'),
    path('dashboard/admin/slots/add/', views.admin_slot_add, name='admin_slot_add'),
    path('dashboard/admin/slots/<int:slot_id>/edit/', views.admin_slot_edit, name='admin_slot_edit'),
    path('dashboard/admin/slots/<int:slot_id>/delete/', views.admin_slot_delete, name='admin_slot_delete'),
    path('dashboard/admin/bookings/', views.admin_bookings_list, name='admin_bookings_list'),
    path('dashboard/admin/bookings/<int:booking_id>/edit/', views.admin_booking_edit, name='admin_booking_edit'),
    path('dashboard/admin/users/', views.admin_users_list, name='admin_users_list'),
    path('dashboard/admin/users/<int:user_id>/edit/', views.admin_user_edit, name='admin_user_edit'),
    path('slots/manage/', views.manage_slots, name='manage_slots'),
    path('slots/add/', views.add_slot, name='add_slot'),
    path('slot/book/<int:slot_id>/', views.book_slot, name='book_slot'),
    path('booking/<int:booking_id>/', views.booking_detail, name='booking_detail'),
    path('checkout/<int:booking_id>/', views.checkout, name='checkout'),
    path('bill/pdf/<int:booking_id>/', views.generate_bill_pdf, name='bill_pdf'),
]
