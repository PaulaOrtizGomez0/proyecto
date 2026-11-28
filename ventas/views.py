# ventas/views.py

from urllib.parse import urlencode
from decimal import Decimal
import uuid
from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import (
    ListView,
    CreateView,
    TemplateView,
    FormView,
)

from core.mixins import RolRequiredMixin

from .models import Pedido
from .services import CartService, crear_pedido_desde_carrito
from .forms import CheckoutPublicoForm

from auditoria.services import registrar_evento
from notificaciones.services import crear_notificacion_para_roles


# =====================================================
# CONFIGURACIÓN WHATSAPP
# =====================================================

WHATSAPP_NUMBER = "56990387720"


def formatear_pesos(valor):
    valor = Decimal(str(valor or 0))
    return f"${valor:,.0f}".replace(",", ".")



def construir_mensaje_whatsapp(datos, lineas, total, numero=None):

    sector = datos["sector_entrega"]

    lineas_mensaje = [
        "*NUEVO PEDIDO - PLANTA SAN MIGUEL*",
        "",
        "*DATOS DEL CLIENTE*",
        f"Nombre: {datos['nombre']}",
        f"Telefono: {datos['telefono']}",
        f"Correo: {datos['correo']}",
        "",
        "*DIRECCION DE ENTREGA*",
        datos["direccion"],
        f"Sector: {sector.nombre}",
        "",
        "*PRODUCTOS SOLICITADOS*",
    ]

    if numero:
        lineas_mensaje.insert(1, f"Pedido: {numero}")

    for linea in lineas:
        lineas_mensaje.append(
            f"- {linea.producto.nombre} "
            f"({linea.producto.presentacion_litros} L) "
            f"x {linea.cantidad}: "
            f"{formatear_pesos(linea.subtotal)}"
        )

    forma_pago = dict(
        Pedido.FORMA_PAGO_CHOICES
    ).get(datos["forma_pago"], datos["forma_pago"])

    lineas_mensaje.extend([
        "",
        f"*TOTAL: {formatear_pesos(total)}*",
        f"Forma de pago: {forma_pago}",
    ])

    if datos.get("comentarios"):
        lineas_mensaje.extend([
            "",
            "*OBSERVACIONES*",
            datos["comentarios"],
        ])

    lineas_mensaje.extend([
        "",
        "Hola, quisiera confirmar este pedido "
        "y coordinar su entrega. Gracias."
    ])

    return "\n".join(lineas_mensaje)


def obtener_url_whatsapp(datos, lineas, total, numero=None):

    mensaje = construir_mensaje_whatsapp(
        datos,
        lineas,
        total, numero
    )

    parametros = urlencode({
        "text": mensaje
    })

    return f"https://wa.me/{WHATSAPP_NUMBER}?{parametros}"



# =====================================================
# VENTAS INTERNAS
# =====================================================

from django.db.models import Q, Count
from django.shortcuts import get_object_or_404
from django.views.generic import DetailView
from .forms import PedidoInternoForm, LineasPedidoFormSet
from .services import CartLine, crear_pedido_interno, cancelar_pedido

ROLES_LECTURA_VENTAS = ["ADMIN", "OPERARIO", "GERENTE"]

class PedidoListView(RolRequiredMixin, ListView):
    model = Pedido
    template_name = "ventas/pedidos_list.html"
    context_object_name = "pedidos"
    roles_permitidos = ROLES_LECTURA_VENTAS

    def get_queryset(self):
        qs = Pedido.objects.select_related("cliente", "sector_entrega").order_by("-fecha", "-pk")
        estado = self.request.GET.get("estado", "")
        q = self.request.GET.get("q", "").strip()
        if estado in dict(Pedido.ESTADO_CHOICES):
            qs = qs.filter(estado=estado)
        if q:
            qs = qs.filter(Q(numero__icontains=q) | Q(cliente__nombre__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        conteos = dict(Pedido.objects.values_list("estado").annotate(n=Count("pk")))
        ctx.update(indicadores=[(label, conteos.get(key, 0)) for key, label in Pedido.ESTADO_CHOICES], estados=Pedido.ESTADO_CHOICES, estado=self.request.GET.get("estado", ""), q=self.request.GET.get("q", ""))
        return ctx

class PedidoDetalleView(RolRequiredMixin, DetailView):
    model = Pedido
    template_name = "ventas/pedido_detalle.html"
    context_object_name = "pedido"
    roles_permitidos = ROLES_LECTURA_VENTAS

    def get_queryset(self):
        return Pedido.objects.select_related("cliente", "sector_entrega").prefetch_related("detalles__producto", "rutas")

class PedidoCreateView(RolRequiredMixin, FormView):
    form_class = PedidoInternoForm
    template_name = "ventas/pedido_form.html"
    roles_permitidos = ["ADMIN", "OPERARIO"]

    def get_initial(self):
        token = self.request.session.get("pedido_interno_token")
        if not token:
            token = uuid.uuid4().hex
            self.request.session["pedido_interno_token"] = token
        return {"token": token}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if "lineas" not in ctx:
            ctx["lineas"] = LineasPedidoFormSet(self.request.POST if self.request.method == "POST" else None)
        return ctx

    def form_valid(self, form):
        lineas = LineasPedidoFormSet(self.request.POST)
        if not lineas.is_valid():
            return self.render_to_response(self.get_context_data(form=form, lineas=lineas))
        datos = form.cleaned_data
        token = self.request.session.get("pedido_interno_token")
        if not token or datos["token"] != token:
            form.add_error(None, "Formulario vencido. Vuelve a abrir Nuevo pedido.")
            return self.form_invalid(form)
        cliente = datos["cliente"]
        productos = [CartLine(f.cleaned_data["producto"], f.cleaned_data["cantidad"], f.cleaned_data["producto"].precio_lista) for f in lineas if f.cleaned_data]
        try:
            pedido = crear_pedido_interno(cliente, cliente.sector_entrega, datos["forma_pago"], productos, self.request.user, datos["comentarios"], numero="INT"+token[:17].upper())
        except (ValidationError, IntegrityError) as error:
            form.add_error(None, error if isinstance(error, ValidationError) else "No se pudo registrar el pedido o ya existe.")
            return self.form_invalid(form)
        self.request.session.pop("pedido_interno_token", None)
        messages.success(self.request, "Pedido interno registrado correctamente.")
        return redirect("ventas:pedido_detalle", pk=pedido.pk)

class PedidoCancelarView(RolRequiredMixin, View):
    roles_permitidos = ["ADMIN"]
    def post(self, request, pk):
        get_object_or_404(Pedido, pk=pk)
        try:
            cancelar_pedido(pk, request.user)
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages), extra_tags="danger")
        else:
            messages.success(request, "Pedido cancelado. Existencias liberadas.")
        return redirect("ventas:pedido_detalle", pk=pk)


# =====================================================
# CARRITO PÚBLICO
# =====================================================

class CarritoView(TemplateView):

    template_name = "ventas/carrito.html"

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        cart = CartService(self.request)

        ctx["items"] = list(cart)
        ctx["total"] = cart.total()

        return ctx


class CarritoAgregarView(View):

    def post(self, request, producto_id):

        cart = CartService(request)

        try:
            cantidad = int(
                request.POST.get("cantidad", "1")
            )
        except ValueError:
            cantidad = 1

        if cantidad <= 0:

            messages.error(
                request,
                "La cantidad debe ser mayor a cero."
            )

            return redirect(
                "productos:catalogo_publico"
            )

        cart.add(producto_id, cantidad)

        messages.success(
            request,
            "Producto agregado al carrito."
        )

        return redirect(
            "productos:catalogo_publico"
        )


# =====================================================
# ACTUALIZAR CARRITO
# =====================================================

def carrito_actualizar(request, producto_id):

    if request.method != "POST":
        return redirect("ventas:carrito")

    try:
        cantidad = int(
            request.POST.get("cantidad", "1")
        )
    except ValueError:
        cantidad = 1

    cart = CartService(request)

    cart.set(producto_id, max(1, cantidad))

    return redirect("ventas:carrito")


# =====================================================
# ELIMINAR PRODUCTO
# =====================================================

class CarritoEliminarView(View):

    def post(self, request, producto_id):

        cart = CartService(request)

        cart.remove(producto_id)

        messages.info(
            request,
            "Producto eliminado del carrito."
        )

        return redirect("ventas:carrito")


# =====================================================
# CHECKOUT PÚBLICO
# =====================================================


class CheckoutPublicoView(FormView):
    template_name = "ventas/checkout_publico.html"
    form_class = CheckoutPublicoForm

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cart = CartService(self.request)
        ctx["items"] = list(cart)
        ctx["total"] = cart.total()
        if not self.request.session.get("checkout_token"):
            self.request.session["checkout_token"] = uuid.uuid4().hex
        ctx["checkout_token"] = self.request.session["checkout_token"]
        return ctx

    def form_valid(self, form):
        session = self.request.session
        token = session.get("checkout_token")
        enviado = self.request.POST.get("checkout_token")
        if not token or enviado != token:
            if enviado and enviado == session.get("checkout_token_consumido") and session.get("checkout_whatsapp", {}).get("numero"):
                return redirect("ventas:pedido_confirmacion")
            form.add_error(None, "Actualiza el formulario antes de confirmar el pedido.")
            return self.form_invalid(form)

        cart = CartService(self.request)
        lineas = list(cart)
        total = sum((linea.subtotal for linea in lineas), Decimal("0.00"))
        if not lineas or total <= 0:
            form.add_error(None, "El carrito está vacío o no tiene un total válido.")
            return self.form_invalid(form)
        datos = form.cleaned_data
        numero = "WEB" + token[:17].upper()
        try:
            with transaction.atomic():
                pedido = crear_pedido_desde_carrito(lineas, datos, numero=numero)
                whatsapp_url = obtener_url_whatsapp(datos, lineas, total, pedido.numero)
        except (ValidationError, ValueError) as error:
            form.add_error(None, error if isinstance(error, ValidationError) else str(error))
            return self.form_invalid(form)
        except IntegrityError:
            # La restricción UNIQUE del número impide repetir el mismo token.
            form.add_error(None, "No se pudo registrar el pedido o ya fue registrado. Consulta con administración antes de reintentar.")
            return self.form_invalid(form)

        solicitud = {
            "numero": pedido.numero,
            "nombre": datos["nombre"],
            "telefono": datos["telefono"],
            "correo": datos["correo"],
            "direccion": datos["direccion"],
            "sector": datos["sector_entrega"].nombre,
            "forma_pago": dict(
                Pedido.FORMA_PAGO_CHOICES
            ).get(datos["forma_pago"]),
            "comentarios": datos.get("comentarios", ""),
            "items": [
                {
                    "nombre": linea.producto.nombre,
                    "presentacion": str(
                        linea.producto.presentacion_litros
                    ),
                    "cantidad": linea.cantidad,
                    "precio": str(linea.precio_unitario),
                    "subtotal": str(linea.subtotal),
                }
                for linea in lineas
            ],
            "total": str(total),
            "whatsapp_url": whatsapp_url,
        }

        session["checkout_whatsapp"] = solicitud
        session["checkout_token_consumido"] = token
        session.pop("checkout_token", None)

        # Vaciar carrito después de preparar la solicitud.
        cart.clear()

        messages.success(
            self.request,
            "Tu pedido fue registrado. "
            "Envíalo por WhatsApp para coordinar la entrega."
        )

        return redirect(
            "ventas:pedido_confirmacion"
        )


class PedidoConfirmacionView(TemplateView):

    template_name = "ventas/pedido_confirmacion.html"

    def get(self, request, *args, **kwargs):

        if not request.session.get("checkout_whatsapp", {}).get("numero"):

            messages.info(
                request,
                "No tienes una solicitud preparada."
            )

            return redirect(
                "productos:catalogo_publico"
            )

        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        ctx["solicitud"] = (
            self.request.session["checkout_whatsapp"]
        )

        return ctx
