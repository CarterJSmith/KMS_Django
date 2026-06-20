from django.urls import include, path

from . import views

urlpatterns = [
    path('', views.building_dashboard, name='building_dashboard'),
    path('residents/', include('Resident.urls')),
    path('orders/', include('orders.urls')),
    path('menus/', include('menus.urls')),
]
