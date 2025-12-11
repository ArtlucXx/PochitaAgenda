# agenda/urls.py
from django.urls import path
from . import views

app_name = "agenda"

urlpatterns = [
    # Login
    path("", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Panel
    path("panel/", views.inicio, name="inicio"),
    path("demo/", views.demo_login, name="demo_login"),

    # Citas
    path("citas/", views.listar_citas, name="listar_citas"),
    path("citas/<int:bloque_id>/agendar/", views.agendar_cita, name="agendar_cita"),
    path("citas/<int:bloque_id>/cancelar/", views.cancelar_cita, name="cancelar_cita"),

    # Disponibilidad
    path("disponibilidad/registrar/", views.registrar_disponibilidad,
         name="registrar_disponibilidad"),
    path("disponibilidad/buscar/", views.buscar_disponibilidad,
         name="buscar_disponibilidad"),
    path("disponibilidad/gestionar/", views.gestionar_disponibilidad,
         name="gestionar_disponibilidad"),
    path("disponibilidad/<int:bloque_id>/bloquear/", views.bloquear_bloque,
         name="bloquear_bloque"),
    path("disponibilidad/<int:bloque_id>/liberar/", views.liberar_bloque,
         name="liberar_bloque"),
    path("disponibilidad/modificar/", views.modificar_disponibilidad,
         name="modificar_disponibilidad"),

    # Alertas
    path("alertas/", views.listar_alertas, name="listar_alertas"),

    # Replanificación (HU006)
    path("replanificacion/", views.replanificar_horarios,
         name="replanificar_horarios"),
]
