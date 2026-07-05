from django.urls import include, path

from . import views

urlpatterns = [
    path('', views.building_dashboard, name='building_dashboard'),
    path('accounts/', views.account_list, name='account_list'),
    path('accounts/create/', views.account_create, name='account_create'),
    path('accounts/<int:pk>/password/', views.account_reset_password, name='account_reset_password'),
    path('accounts/<int:pk>/unlock/', views.account_unlock, name='account_unlock'),
    path('accounts/<int:pk>/deactivate/', views.account_deactivate, name='account_deactivate'),
    path('accounts/<int:pk>/reactivate/', views.account_reactivate, name='account_reactivate'),
    path('residents/', include('Resident.urls')),
    path('orders/', include('orders.urls')),
    path('menus/', include('menus.urls')),
]
