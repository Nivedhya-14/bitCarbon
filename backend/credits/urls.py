from django.urls import path

from . import views

urlpatterns = [
    path('stats/', views.my_stats),
    path('requests/', views.MyRequests.as_view()),
    path('retire/', views.retire),
    path('activity/', views.activity),
    path('admin/stats/', views.admin_stats),
    path('admin/requests/', views.AdminRequests.as_view()),
    path('admin/requests/<int:pk>/<str:action>/', views.review),
    path('contact/', views.contact_submit, name='contact_submit'),
    path('credits/contact/', views.contact_submit),
]
