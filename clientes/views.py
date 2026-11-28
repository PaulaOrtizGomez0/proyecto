from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, TemplateView
from core.mixins import RolRequiredMixin
from .models import Cliente
from .forms import ClienteForm


class RegistroClienteView(TemplateView):
    template_name = "clientes/registro_cliente.html"
    http_method_names = ["get", "head", "options"]


class ClienteListView(RolRequiredMixin, ListView):
    model = Cliente
    template_name = "clientes/cliente_list.html"
    context_object_name = "clientes"
    roles_permitidos = ["ADMIN", "OPERARIO", "GERENTE"]
    paginate_by = 25

    def get_queryset(self):
        qs = Cliente.objects.select_related("sector_entrega").order_by("nombre", "pk")
        q = self.request.GET.get("q", "").strip()
        estado = self.request.GET.get("estado", "")
        if q:
            rut = q.replace(".", "").replace(" ", "")
            filtros = Q(nombre__icontains=q) | Q(email__icontains=q) | Q(telefono__icontains=q)
            if "-" in rut:
                numero, dv = rut.rsplit("-", 1)
                filtros |= Q(rut__iexact=numero, dv__iexact=dv)
            else:
                filtros |= Q(rut__icontains=rut)
            qs = qs.filter(filtros)
        if estado in ("activo", "inactivo"):
            qs = qs.filter(activo=(estado == "activo"))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "").strip()
        context["estado"] = self.request.GET.get("estado", "")
        return context


class ClienteCreateView(RolRequiredMixin, CreateView):
    model = Cliente
    form_class = ClienteForm
    template_name = "clientes/cliente_form.html"
    success_url = reverse_lazy("clientes_lista")
    roles_permitidos = ["ADMIN", "OPERARIO"]
