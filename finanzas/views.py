from django.shortcuts import render

# Create your views here.



from django.utils import timezone
from django.views.generic import TemplateView

from core.mixins import RolRequiredMixin

from .forms import FiltroFinancieroForm
from .resumen import obtener_resumen_gastos


class AccesoFinanzasMixin(RolRequiredMixin):

    roles_permitidos = ["ADMIN", "GERENTE"]

    def test_func(self):

        usuario = self.request.user

        if not usuario.is_authenticated or not usuario.is_active:
            return False

        return super().test_func()


class FinanzasDashboardView(
    AccesoFinanzasMixin,
    TemplateView
):

    template_name = "finanzas/dashboard.html"

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        hoy = timezone.localdate()

        datos = {
            "desde": hoy.replace(day=1).isoformat(),
            "hasta": hoy.isoformat(),
            "origen": "REAL"
        }

        for campo in ("desde", "hasta", "origen"):

            if campo in self.request.GET:
                datos[campo] = self.request.GET[campo]

        form = FiltroFinancieroForm(datos)

        ctx["form"] = form
        ctx["resumen"] = None

        ctx["puede_gestionar"] = (
            self.request.user.is_superuser
            or self.request.user.rol == "ADMIN"
        )

        if form.is_valid():

            filtros = form.cleaned_data

            ctx["resumen"] = obtener_resumen_gastos(
                desde=filtros["desde"],
                hasta=filtros["hasta"],
                origen=filtros["origen"]
            )

        return ctx

