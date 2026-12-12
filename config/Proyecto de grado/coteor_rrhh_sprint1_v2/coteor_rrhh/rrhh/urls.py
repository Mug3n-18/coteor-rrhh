from django.urls import path

from . import (views, views_aguinaldo, views_asistencia, views_contratos, views_finiquito, views_permisos,
               views_planilla, views_recibo, views_reportes, views_auditoria)

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    # Empleados (Sprint 1)
    path("empleados/", views.EmpleadoListView.as_view(), name="empleado_list"),
    path("empleados/nuevo/", views.EmpleadoCreateView.as_view(), name="empleado_create"),
    path("empleados/<int:pk>/", views.EmpleadoDetailView.as_view(), name="empleado_detail"),
    path("empleados/<int:pk>/editar/", views.EmpleadoUpdateView.as_view(), name="empleado_update"),
    path("empleados/<int:pk>/baja/", views.EmpleadoEstadoView.as_view(nuevo_estado="INACTIVO"), name="empleado_baja"),
    path("empleados/<int:pk>/reactivar/", views.EmpleadoEstadoView.as_view(nuevo_estado="ACTIVO"), name="empleado_reactivar"),
    path("auditoria/", views_auditoria.AuditoriaListView.as_view(), name="auditoria_list"),
    path("auditoria/excel/", views_auditoria.AuditoriaExcelView.as_view(), name="auditoria_excel"),
    # Asistencia (Sprint 2)
    path("asistencia/", views_asistencia.AsistenciaListView.as_view(), name="asistencia_list"),
    path("asistencia/nueva/", views_asistencia.AsistenciaCreateView.as_view(), name="asistencia_create"),
    path("asistencia/<int:pk>/editar/", views_asistencia.AsistenciaUpdateView.as_view(), name="asistencia_update"),
    # Permisos (Sprint 2)
    path("permisos/", views_permisos.PermisoListView.as_view(), name="permiso_list"),
    path("permisos/nuevo/", views_permisos.PermisoCreateView.as_view(), name="permiso_create"),
    path("permisos/<int:pk>/aprobar/", views_permisos.PermisoDecisionView.as_view(nuevo_estado="Aprobado"), name="permiso_aprobar"),
    path("permisos/<int:pk>/rechazar/", views_permisos.PermisoDecisionView.as_view(nuevo_estado="Rechazado"), name="permiso_rechazar"),
    # Contratos (Sprint 2)
    path("contratos/", views_contratos.ContratoListView.as_view(), name="contrato_list"),
    # Planilla (Sprint 3)
    path("planilla/", views_planilla.PlanillaListView.as_view(), name="planilla_list"),
    path("planilla/nueva/", views_planilla.PlanillaCreateView.as_view(), name="planilla_create"),
    path("planilla/<int:pk>/", views_planilla.PlanillaDetailView.as_view(), name="planilla_detail"),
    path("planilla/<int:pk>/excel/", views_planilla.planilla_excel, name="planilla_excel"),
    path("planilla/<int:pk>/eliminar/", views_planilla.PlanillaDeleteView.as_view(), name="planilla_delete"),
    # Recibo de sueldo (Sprint 3)
    path("recibo/", views_recibo.recibo_form, name="recibo_form"),
    path("recibo/pdf/", views_recibo.recibo_pdf, name="recibo_pdf"),
    # Aguinaldo y Prima (Sprint 3)
    path("aguinaldo/", views_aguinaldo.AguinaldoListView.as_view(), name="aguinaldo_list"),
    path("aguinaldo/nuevo/", views_aguinaldo.AguinaldoCreateView.as_view(), name="aguinaldo_create"),
    path("aguinaldo/<int:pk>/editar/", views_aguinaldo.AguinaldoUpdateView.as_view(), name="aguinaldo_update"),
    path("aguinaldo/<int:pk>/eliminar/", views_aguinaldo.AguinaldoDeleteView.as_view(), name="aguinaldo_delete"),
    # Finiquito (Sprint 3)
    path("finiquito/", views_finiquito.FiniquitoListView.as_view(), name="finiquito_list"),
    path("finiquito/nuevo/", views_finiquito.FiniquitoCreateView.as_view(), name="finiquito_create"),
    path("finiquito/<int:pk>/", views_finiquito.FiniquitoDetailView.as_view(), name="finiquito_detail"),
    # Reportes (Sprint 4)
    path("reportes/", views_reportes.reporte_form, name="reportes_form"),
    path("reportes/descargar/", views_reportes.reporte_descargar, name="reportes_descargar"),
]
