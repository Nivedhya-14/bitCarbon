from django.urls import path

from . import superadmin_views as v

urlpatterns = [
    path('overview/', v.overview),
    path('users/', v.users),
    path('users/<int:pk>/', v.user_detail),
    path('users/<int:pk>/password/', v.user_password),
    path('verifiers/', v.verifiers),
    path('requests/', v.all_requests),
    path('retirements/', v.all_retirements),
    path('audit/', v.audit),
]
