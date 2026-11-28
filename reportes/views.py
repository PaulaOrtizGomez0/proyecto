
# reportes/views.py

from django.views.generic import TemplateView
from django.utils import timezone
from django.db.models import Sum, F, Value, DecimalField
from django.db.models.functions import Coalesce

from core.mixins import RolRequiredMixin
from ventas.models import Pedido
from inventario.models import Insumo
from produccion.models import LoteProduccion


class ReporteResumenDiarioView(RolRequiredMixin, TemplateView):

    template_name = "reportes/resumen_diario.html"
    roles_permitidos = ["ADMIN", "GERENTE"]

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        hoy = timezone.localdate()

        # ==========================================
        # 1. PEDIDOS DEL DIA
        # ==========================================

        pedidos_hoy = Pedido.objects.filter(
            fecha=hoy
        ).count()

        # ==========================================
        # 2. PRODUCCION DEL DIA
        # ==========================================

        produccion_hoy = LoteProduccion.objects.filter(
            fecha=hoy
        ).count()

        # ==========================================
        # 3. INSUMOS CON STOCK BAJO
        # ==========================================

        insumos_bajos = (
            Insumo.objects
            .annotate(
                stock_total=Coalesce(
                    Sum("stocks__cantidad"),
                    Value(0),
                    output_field=DecimalField(
                        max_digits=10,
                        decimal_places=2
                    )
                )
            )
            .filter(
                stock_total__lt=F("stock_min")
            )
            .count()
        )

        # ==========================================
        # 4. CONTEXTO DEL REPORTE
        # ==========================================

        ctx.update({

            "pedidos_hoy": pedidos_hoy,

            "produccion_hoy": produccion_hoy,

            "insumos_bajos": insumos_bajos,

            "fecha": hoy,

        })

        return ctx
