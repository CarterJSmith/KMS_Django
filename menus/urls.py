from django.urls import path

from . import views

urlpatterns = [
    path('', views.menu_list, name='menu_list'),
    path('create/', views.menu_create, name='menu_create'),
    path('<int:pk>/', views.menu_detail, name='menu_detail'),
    path('<int:pk>/edit/', views.menu_edit, name='menu_edit'),
    path('<int:pk>/delete/', views.menu_delete, name='menu_delete'),
    path('<int:menu_pk>/items/add/', views.menu_item_add, name='menu_item_add'),
    path('<int:menu_pk>/items/<int:pk>/edit/', views.menu_item_edit, name='menu_item_edit'),
    path('<int:menu_pk>/items/<int:pk>/delete/', views.menu_item_delete, name='menu_item_delete'),
]
