from pathlib import Path
p = Path("logistica/views.py")
s = p.read_text(encoding="utf-8-sig")
old = '        pedidos = form.cleaned_data["pedidos"]\n\n        with transaction.atomic():\n            self.object = form.save(commit=False)'
new = '        pedidos = list(form.cleaned_data["pedidos"])\n\n        with transaction.atomic():\n            from ventas.models import Pedido\n            ids = [p.pk for p in pedidos]\n            pedidos = list(Pedido.objects.select_for_update().filter(pk__in=ids).order_by("pk"))\n            if len(pedidos) != len(ids) or any(p.estado != "PENDIENTE" or p.rutas.exists() for p in pedidos):\n                form.add_error("pedidos", "Algún pedido ya no está disponible para asignar.")\n                return self.form_invalid(form)\n            self.object = form.save(commit=False)'
if new in s:
    print("Bloqueo ya instalado.")
elif s.count(old) == 1:
    backup = p.with_suffix(".py.bak")
    if not backup.exists():
        backup.write_text(s, encoding="utf-8")
    p.write_text(s.replace(old, new), encoding="utf-8")
    print("Bloqueo logístico instalado.")
else:
    raise SystemExit("No coincide la versión de logística. No se modificó el archivo.")
