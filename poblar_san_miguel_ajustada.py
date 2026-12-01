# -*- coding: utf-8 -*-
"""San Miguel: población SINTÉTICA exclusivamente en la BD de demostración ajustada.
Ejecutar desde la raíz Django. Sin argumentos: diagnóstico solo lectura.
--prueba: ventas reducidas y 10.000 filas objetivo (rollback; secuencias pueden avanzar).
--aplicar: 500.000 filas nuevas, transacción única. --objetivo permite ampliar.
No usar en producción ni con el receptor MQTT o servidor web activos.
"""
import argparse
import os
import sys
import math
import random
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

DB = 'psm_demo_ajustada_20261129'
TAG = 'SIM26'
DELIVERY = Decimal('1000')
SECTOR_NORTE_ID = 2
START = date(2022, 1, 1)
IOT_START = date(2026, 11, 1)
LIMIT = date(2026, 11, 29)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--prueba', action='store_true')
    mode.add_argument('--aplicar', action='store_true')
    ap.add_argument('--objetivo', type=int, default=500000)
    args = ap.parse_args()
    if not 500000 <= args.objetivo <= 2000000:
        ap.error('Objetivo permitido: 500000 a 2000000')
    if not Path('manage.py').is_file():
        sys.exit('Ejecuta el archivo desde C:\\SanMiguel\\Proyecto.')
    os.environ['DB_NAME'] = DB
    os.environ['DJANGO_SETTINGS_MODULE'] = 'App_psm.settings'
    import django
    django.setup()
    from django.db import connection, transaction
    from django.apps import apps
    from django.utils import timezone
    from django.conf import settings
    from django.db.models import Sum
    from inventario.services import obtener_bodega_central

    if connection.vendor != 'postgresql':
        sys.exit('ABORTADO: no es PostgreSQL.')
    with connection.cursor() as c:
        c.execute('SELECT current_database(), current_user')
        dest = c.fetchone()
    if dest != (DB, 'psm_user'):
        sys.exit(f'ABORTADO: destino no autorizado: {dest}')
    if not settings.USE_TZ:
        sys.exit('ABORTADO: se requiere USE_TZ=True para conservar fechas históricas.')
    print('BASE ACTIVA:', dest, flush=True)
    tz = ZoneInfo("America/Santiago")
    now = timezone.localtime(timezone=tz)
    # Último día completo: no inventar eventos posteriores a la ejecución.
    end = min(now.date() - timedelta(days=1), LIMIT)
    if end < IOT_START:
        sys.exit('ABORTADO: rango histórico IoT no disponible.')
    M = apps.get_model
    P = M('ventas.Pedido'); D = M('ventas.DetallePedido')
    C = M('clientes.Cliente'); S = M('clientes.SectorEntrega')
    Prod = M('productos.Producto'); Comp = M('productos.ComponenteProducto')
    L = M('produccion.LoteProduccion'); DP = M('produccion.DetalleProduccion')
    CP = M('produccion.ConsumoInsumoProduccion')
    MP = M('inventario.MovimientoStockProducto'); MI = M('inventario.MovimientoInventario')
    I = M('inventario.Insumo'); SI = M('inventario.StockInsumo')
    SP = M('inventario.StockProducto')
    Prov = M('proveedores.Proveedor'); OC = M('compras.OrdenCompra'); DC = M('compras.DetalleOrdenCompra')
    V = M('logistica.Vehiculo'); R = M('logistica.RutaEntrega'); RP = M('logistica.RutaPedido')
    U = M('cuentas.Usuario'); Sen = M('sensores.Sensor'); LS = M('sensores.LecturaSensor')
    Raw = M('sensores.LecturaCrudaESP32'); A = M('sensores.Alerta')
    E = M('planta.EventoPlanta'); Est = M('planta.Estanque')
    bodega = obtener_bodega_central()
    sectores = list(S.objects.filter(pk=SECTOR_NORTE_ID, nombre__iexact='Norte Antofagasta', activo=True))
    productos = list(Prod.objects.filter(pk__in=[12,13,16,17], activo=True).order_by('pk'))
    if len(productos) != 4 or any(p.presentacion_litros not in (10,20) or p.precio_lista <= 0 for p in productos):
        sys.exit('ABORTADO: catálogo de cuatro productos no coincide con lo revisado.')
    if Comp.objects.filter(producto_id__in=[p.pk for p in productos]).exists():
        sys.exit('ABORTADO: productos compuestos no previstos.')
    if not sectores:
        sys.exit('ABORTADO: no se encontro el sector Norte Antofagasta (ID 2) activo.')
    sensores = list(Sen.objects.filter(activo=True).select_related('tipo').order_by('pk'))
    print('BODEGA:', bodega.pk, bodega.nombre)
    print('SECTORES SIMULADOS:', [(s.pk,s.nombre) for s in sectores])
    print('COBERTURA: sector norte de Antofagasta hasta Av. Salvador Allende')
    print('DELIVERY CLP:', DELIVERY, '| recargo actual:', sectores[0].recargo_delivery)
    print('TOTAL PEDIDO: solo productos, segun modelo vigente; delivery separado.')
    print('PRODUCTOS:', [(p.pk,p.nombre,str(p.precio_lista),str(p.presentacion_litros)) for p in productos])
    print('SENSORES:', [(s.pk,s.codigo,s.tipo.codigo,s.unidad) for s in sensores])
    print('ESTANQUES:', list(Est.objects.values_list('pk','nombre','tipo','capacidad_litros')))
    print('PERIODO COMERCIAL:', START, 'a', end)
    print('PERIODO IOT:', IOT_START, 'a', end)
    # No presentar pH estimado como pH real/calibrado.
    def sensor_kind(s):
        code = (s.codigo+' '+s.tipo.codigo).upper()
        if 'PH_RAW' in code or 'PHRAW' in code: return None
        if 'PH_ESTIMADO' in code or 'PH_EST' in code: return 'ph'
        if s.tipo.codigo == 'NIVEL' and ('%' in s.unidad or 'pct' in s.unidad.lower() or 'porcentaje' in s.unidad.lower()): return 'nivel'
        if s.tipo.codigo == 'CONTADOR' and 'RAW' not in code: return 'ir'
        return None
    channels = [(s,sensor_kind(s)) for s in sensores if sensor_kind(s)]
    if not any(k=='nivel' for _,k in channels):
        sys.exit('ABORTADO: no se identificó sensor activo de nivel en porcentaje. Revisar listado.')
    print('CANALES HISTORICOS:', [(s.codigo,k) for s,k in channels])
    already = P.objects.filter(numero__startswith=TAG).exists() or C.objects.filter(email__endswith='@sanmiguel-demo.invalid').exists() or Raw.objects.filter(sensor_id__startswith=TAG).exists()
    if already:
        sys.exit('ABORTADO: ya existe una población SIM26. No se duplicarán registros.')
    # Revisar privilegios para inserciones antes de iniciar. No modificar permisos.
    targets=[P,D,C,L,DP,CP,MP,MI,I,SI,Prov,OC,DC,V,R,RP,U,LS,Raw,A,E]
    with connection.cursor() as c:
        for model in targets:
            table=model._meta.db_table
            c.execute('SELECT has_table_privilege(current_user,%s,\'INSERT\'), pg_get_serial_sequence(%s,\'id\')',[table,table])
            allowed,seq=c.fetchone()
            if not allowed: sys.exit('ABORTADO: falta INSERT en '+table)
            if seq:
                c.execute('SELECT has_sequence_privilege(current_user,%s,\'USAGE\')',[seq])
                if not c.fetchone()[0]: sys.exit('ABORTADO: falta USAGE en '+seq)
    print('COSTOS DE INSUMOS 2026 CLP: tapa 60, sello 16, sticker 350, envase 10L 2261, envase 20L 3213 (envases con IVA).')
    print('GASTOS GENERALES Y COSTO LABORAL: requieren modelo financiero separado; no se insertan como compras ficticias.')
    print('DIAGNOSTICO: OK', flush=True)
    if not (args.prueba or args.aplicar):
        print('Sin cambios. Siguiente paso: --prueba (transacción revertida).')
        return
    rng = random.Random(261129)
    target = 10000 if args.prueba else args.objetivo
    n_clients = 40 if args.prueba else 400
    counts = Counter()
    def dt(d,h=0,m=0,s=0):
        return datetime.combine(d,time(h,m,s),tzinfo=tz)
    def stamp(when):
        return dict(created_at=when,updated_at=when)
    def add(model, objs):
        if not objs: return []
        # bulk_create no ejecuta save ni señales. Los totales y movimientos
        # se calculan explícitamente. Preservar auto_now/auto_now_add históricos.
        fields=[]
        for f in model._meta.local_concrete_fields:
            if getattr(f,'auto_now',False) or getattr(f,'auto_now_add',False):
                fields.append((f,f.auto_now,f.auto_now_add)); f.auto_now=False; f.auto_now_add=False
        try:
            model.objects.bulk_create(objs,batch_size=2000)
        finally:
            for f,a,b in fields: f.auto_now=a; f.auto_now_add=b
        if any(o.pk is None for o in objs): raise RuntimeError('No se recuperaron PK de '+model._meta.label)
        counts[model._meta.label]+=len(objs)
        return objs
    def one(model, **kwargs): return add(model,[model(**kwargs)])[0]
    def note(s): print(s,flush=True)
    def check(ok,msg):
        if not ok: raise RuntimeError(msg)
    days=[START+timedelta(days=i) for i in range((end-START).days+1)]
    # Hipótesis sintéticas, NO ventas reales. Unidades entregadas por mes.
    # Temporada alta septiembre-mayo, picos diciembre-febrero.
    ranges={1:(650,1000),2:(650,950),3:(500,750),4:(450,700),5:(400,650),6:(220,400),7:(200,380),8:(250,420),9:(400,600),10:(450,700),11:(500,750),12:(650,1000)}
    growth={2022:.55,2023:.68,2024:.80,2025:.92,2026:1.0}
    product_ids=[p.pk for p in productos]; byid={p.pk:p for p in productos}
    months=defaultdict(list)
    for d in days: months[(d.year,d.month)].append(d)
    order_specs=[]; monthly_targets={}
    for (year,month),mdays in sorted(months.items()):
        import calendar
        frac=len(mdays)/calendar.monthrange(year,month)[1]
        scale=growth[year]*frac*(.025 if args.prueba else 1)
        low,high=ranges[month]
        total=max(1,round(rng.randint(low,high)*scale))
        # Los envases nuevos son ocasionales y se reponen en lotes pequeños.
        new20=min(total,round(rng.randint(12,20)*scale))
        new10=min(total-new20,round(rng.choice([0,0,0,2,3,5])*scale))
        if args.prueba:
            # Ejercitar también compras y ventas de envases nuevos en la prueba reducida.
            new20=min(total,1 if month in (1,3,9,12) else 0)
            new10=min(total-new20,1 if month in (2,11) else 0)
        rec=total-new20-new10
        rec20=round(rec*rng.uniform(.76,.84))
        left=Counter({12:rec20,13:rec-rec20,16:new10,17:new20})
        monthly_targets[(year,month)]=dict(left)
        day_weights=[.30 if d.weekday()==6 else 1 for d in mdays]
        initial=len(order_specs)
        while sum(left.values()):
            enterprise=rng.random()<.16
            cap=rng.randint(5,15) if enterprise else rng.choices([1,2,3,4],weights=[30,40,23,7])[0]
            picks=Counter()
            for j in range(min(cap,sum(left.values()))):
                keys=[k for k,v in left.items() if v>0]
                pid=rng.choices(keys,weights=[left[k] for k in keys])[0]
                left[pid]-=1; picks[pid]+=1
            d=rng.choices(mdays,weights=day_weights)[0]
            order_specs.append((d,enterprise,list(picks.items()),'ENTREGADO'))
        delivered=len(order_specs)-initial
        for j in range(round(delivered*.045)):
            d=rng.choices(mdays,weights=day_weights)[0]
            order_specs.append((d,False,[(rng.choices([12,13],weights=[80,20])[0],rng.randint(1,3))],'CANCELADO'))
    order_specs.sort(key=lambda x:x[0]); n_orders=len(order_specs)
    note(f'Pedidos previstos: {n_orders} | Unidades entregadas previstas: {sum(sum(v.values()) for v in monthly_targets.values())}')
    firstnames='Ana Camila Daniela Elena Francisca Gabriela Isabel Javiera Laura Lucia Maria Natalia Paula Rosa Sofia Andres Benjamin Carlos Diego Eduardo Felipe Gabriel Javier Luis Marco Miguel Nicolas Pablo Pedro Rodrigo Tomas'.split()
    surnames='Alvarez Araya Bravo Campos Castillo Contreras Cortes Diaz Espinoza Fernandez Flores Fuentes Garcia Gonzalez Herrera Jimenez Lopez Martinez Morales Munoz Navarro Perez Ramirez Rojas Romero Salas Sanchez Silva Soto Torres Vargas Vega'.split()
    with transaction.atomic():
        # Impide dos ejecuciones de este mismo generador de forma simultánea.
        with connection.cursor() as c:
            c.execute('SELECT pg_try_advisory_xact_lock(260129500)')
            check(c.fetchone()[0],'Otro generador está ejecutándose.')
        check(not P.objects.filter(numero__startswith=TAG).exists(),'Ya existe una población.')
        # Configuracion de tarifa solo en la BD de demostracion. En --prueba se revierte.
        S.objects.filter(pk=SECTOR_NORTE_ID).update(recargo_delivery=DELIVERY)
        client_rows=[]
        for i in range(n_clients):
            # Un grupo de clientes desde el comienzo y nuevos clientes progresivos.
            d=START if i<max(5,n_clients//6) else rng.choice(days)
            sector=rng.choice(sectores)
            name=f'{rng.choice(firstnames)} {rng.choice(surnames)} {rng.choice(surnames)}'
            if i%7==0: name=f'{["Empresa industrial","Colegio","Restaurante","Comercial"][i//7%4]} Demo {i:04d}'
            client_rows.append(C(nombre=f'[SIM] {name}',rut=None,dv='',direccion=f'Direccion ficticia {i+1:04d}, sector norte (hasta Salvador Allende)',email=f'cliente{i+1:05d}@sanmiguel-demo.invalid',telefono='',sector_entrega=sector,**stamp(dt(d,8))))
        clients=add(C,client_rows)
        clients.sort(key=lambda x:x.created_at)
        drivers=[U(username=f'{TAG}_conductor{i}',first_name=f'Conductor {i}',last_name='Simulado',email=f'conductor{i}@sanmiguel-demo.invalid',rol='OPERARIO',is_active=False,is_staff=False,is_superuser=False,date_joined=dt(START,6)) for i in range(1,2)]
        for driver in drivers: driver.set_unusable_password()
        add(U,drivers)
        vehicles=add(V,[V(patente=f'SIM{i:03d}',marca_modelo=f'[SIM] Furgon reparto {i}',capacidad_carga_kg=1000,**stamp(dt(START,6))) for i in range(1,2)])
        suppliers=add(Prov,[Prov(nombre=f'[SIM] Proveedor {n}',rut=None,dv='',email=f'proveedor{i}@sanmiguel-demo.invalid',telefono='',direccion='Direccion ficticia',contacto='Contacto simulado',**stamp(dt(START,6))) for i,n in enumerate(['Envases','Tapas y sellos','Insumos de embalaje'],1)])
        items=add(I,[I(nombre='[SIM] '+n,tipo_insumo=t,unidad='unidad',stock_min=20,**stamp(dt(START,6))) for n,t in [('Tapas','ENVASE'),('Sellos','OTRO'),('Envase 10L','ENVASE'),('Envase 20L','ENVASE'),('Stickers','OTRO')]])
        stock_original=list(SP.objects.order_by('pk').values_list('pk','cantidad'))
        # Plan de ventas: los pedidos históricos se entregan o cancelan;
        # no se reserva stock actual con pedidos ficticios pendientes.
        orders=[]; plans=[]; eligible=[]; ci=0; daily=defaultdict(Counter)
        for i,(d,enterprise,picks,status) in enumerate(order_specs,1):
            while ci<len(clients) and clients[ci].created_at.date()<=d:
                eligible.append(clients[ci]); ci+=1
            check(bool(eligible),'No hay clientes elegibles.')
            # Diferencia empresas y particulares, conservando la recurrencia.
            prefixes=('Empresa industrial','Colegio','Restaurante','Comercial')
            pool=[x for x in eligible if x.nombre.removeprefix('[SIM] ').startswith(prefixes)==enterprise] or eligible
            customer=pool[int((rng.random()**1.6)*len(pool))]
            lines=[]
            for pid,qty in picks:
                price=int(byid[pid].precio_lista)
                if d.year!=2026: price=max(50,round(price*{2022:.76,2023:.82,2024:.89,2025:.95}[d.year]/50)*50)
                lines.append((pid,qty,price))
            when=dt(d,9+rng.randrange(4),rng.randrange(60),rng.randrange(60))
            order= P(numero=f'{TAG}-{i:06d}',cliente=customer,sector_entrega=customer.sector_entrega,fecha=d,estado=status,total=sum(q*pr for _,q,pr in lines),origen='INTERNO',forma_pago=rng.choices(['EFECTIVO','TRANSFERENCIA'],weights=[max(25,65-(d.year-2022)*9),min(75,35+(d.year-2022)*9)])[0],comentarios_cliente='[SIM] Historico de demostracion | Tarifa delivery: $1.000, no incluida en total de productos.',created_at=when,updated_at=dt(d,18))
            orders.append(order); plans.append(lines)
            if status=='ENTREGADO': daily[d].update({pid:qty for pid,qty,_ in lines})
        add(P,orders)
        details=[]; sale_mov=[]; byday=defaultdict(list)
        for o,lines in zip(orders,plans):
            for pid,q,pr in lines:
                details.append(D(pedido=o,producto_id=pid,cantidad=q,precio_unitario=pr,**stamp(o.created_at)))
                if o.estado=='ENTREGADO': sale_mov.append(MP(producto_id=pid,ubicacion=bodega,pedido=o,tipo_movimiento='SALIDA',cantidad=q,comentario='[SIM] Entrega historica',**stamp(dt(o.fecha,18))))
            if o.estado=='ENTREGADO':
                # Agua + margen por envase.
                kg=sum((int(byid[pid].presentacion_litros)+2)*q for pid,q,_ in lines)
                byday[o.fecha].append((o,kg))
        add(D,details)
        note(f'Ventas: {len(orders)} pedidos, {len(details)} detalles')
        # Lotes diarios: cada salida entregada tiene una entrada de producción
        # equivalente. El historial sintético tiene saldo neto cero en productos.
        lot_dates=sorted(daily)
        pur=None  # No vincular lotes históricos a un estanque de maqueta de 1 L.
        lots=add(L,[L(fecha=d,hora_inicio=time(6,30),hora_fin=time(12),estanque=pur,litros=sum(int(byid[p].presentacion_litros)*q for p,q in daily[d].items()),estado='FINALIZADO',observaciones='[SIM] Produccion historica',created_at=dt(d,6,30),updated_at=dt(d,12)) for d in lot_dates])
        prod_details=[]; prod_mov=[]; usage={}; sticker_carry=defaultdict(float)
        for lot in lots:
            qs=daily[lot.fecha]
            for pid,q in qs.items():
                prod_details.append(DP(lote=lot,producto_id=pid,cantidad=q,**stamp(dt(lot.fecha,11))))
                prod_mov.append(MP(producto_id=pid,ubicacion=bodega,lote_produccion=lot,tipo_movimiento='ENTRADA',cantidad=q,comentario='[SIM] Produccion finalizada',**stamp(dt(lot.fecha,12))))
            total=sum(qs.values())
            key=(lot.fecha.year,lot.fecha.month)
            month_total=sum(monthly_targets[key].values())
            sticker_target=min(month_total,round(200*growth[key[0]]*(.025 if args.prueba else 1)))
            sticker_carry[key]+=total*sticker_target/max(1,month_total)
            stickers=int(sticker_carry[key]+1e-8); sticker_carry[key]-=stickers
            consumption=Counter({items[0].pk:total,items[1].pk:total,items[2].pk:qs.get(16,0),items[3].pk:qs.get(17,0),items[4].pk:stickers})
            usage[lot.pk]=+consumption
        add(DP,prod_details); add(MP,prod_mov); add(MP,sale_mov)
        check(Counter({p:sum(q[p] for q in daily.values()) for p in product_ids})==Counter({p:sum(m.cantidad for m in sale_mov if m.producto_id==p) for p in product_ids}),'Descuadre de inventario de productos')
        note(f'Produccion: {len(lots)} lotes, {len(prod_details)} detalles')
        # Compras a medida que se agotan existencias, antes de consumir.
        # Costos actuales informados: envases con IVA; precios históricos estimados.
        batch={items[0].pk:1000,items[1].pk:1000,items[2].pk:5,items[3].pk:20,items[4].pk:200}
        cost={items[0].pk:60,items[1].pk:16,items[2].pk:2261,items[3].pk:3213,items[4].pk:350}
        available=Counter(); purchases=defaultdict(Counter)
        for lot in lots:
            for iid,q in usage[lot.pk].items():
                if available[iid]<q:
                    qty=math.ceil((q-available[iid])/batch[iid])*batch[iid]
                    purchases[lot.fecha][iid]+=qty; available[iid]+=qty
                available[iid]-=q
                check(available[iid]>=0,'Consumo de insumo sin stock')
        reserves={i:available[i] for i in batch}
        oc_rows=[]; oc_specs=[]
        for i,(d,qtys) in enumerate(sorted(purchases.items()),1):
            specs=[(iid,q,max(1,round(cost[iid]*{2022:.80,2023:.85,2024:.90,2025:.95,2026:1}[d.year]))) for iid,q in qtys.items() if q>0]
            oc_rows.append(OC(numero=f'{TAG}-OC-{i:05d}',proveedor=suppliers[(i-1)%len(suppliers)],ubicacion=bodega,fecha=d,fecha_recepcion=dt(d,6),estado='RECEPCIONADA',total=sum(q*p for _,q,p in specs),created_at=dt(d,5),updated_at=dt(d,6)))
            oc_specs.append(specs)
        add(OC,oc_rows)
        dc_rows=[]
        for oc,spec in zip(oc_rows,oc_specs):
            dc_rows.extend(DC(orden_compra=oc,insumo_id=i,cantidad=q,costo_unitario=p,**stamp(oc.created_at)) for i,q,p in spec)
        add(DC,dc_rows)
        ins_in=add(MI,[MI(insumo_id=d.insumo_id,ubicacion=bodega,detalle_orden_compra=d,tipo_movimiento='ENTRADA',cantidad=d.cantidad,comentario='[SIM] Recepcion OC',**stamp(d.orden_compra.fecha_recepcion)) for d in dc_rows])
        ins_out=[]; consume_specs=[]
        for lot in lots:
            for iid,q in usage[lot.pk].items():
                ins_out.append(MI(insumo_id=iid,ubicacion=bodega,tipo_movimiento='SALIDA',cantidad=q,comentario='[SIM] Consumo de produccion',**stamp(dt(lot.fecha,10))))
                consume_specs.append((lot,iid,q))
        add(MI,ins_out)
        add(CP,[CP(lote=lot,insumo_id=i,ubicacion=bodega,movimiento=m,cantidad=q,observaciones='[SIM] Consumo historico',**stamp(m.created_at)) for (lot,i,q),m in zip(consume_specs,ins_out)])
        bal=Counter()
        for m in ins_in: bal[m.insumo_id]+=m.cantidad
        for m in ins_out: bal[m.insumo_id]-=m.cantidad
        check(all(bal[i]==q for i,q in reserves.items()),'Descuadre de insumos')
        add(SI,[SI(insumo_id=i,ubicacion=bodega,cantidad=q,created_at=dt(START,6),updated_at=dt(end,18)) for i,q in reserves.items()])
        note(f'Compras: {len(oc_rows)} ordenes, {len(dc_rows)} detalles')
        # Rutas de entregas, respetando capacidad de carga y una ruta por pedido.
        routes=[]; route_groups=[]
        for d,entries in sorted(byday.items()):
            group=[]; weight=0
            for o,kg in entries:
                check(kg<=1000,'Pedido excede capacidad de vehiculo')
                if group and weight+kg>1000:
                    route_groups.append(group); routes.append(R(fecha=d,vehiculo=vehicles[len(routes)%len(vehicles)],conductor=drivers[len(routes)%len(drivers)],estado='ENTREGADA',created_at=dt(d,13),updated_at=dt(d,18))); group=[]; weight=0
                group.append(o); weight+=kg
            if group:
                route_groups.append(group); routes.append(R(fecha=d,vehiculo=vehicles[len(routes)%len(vehicles)],conductor=drivers[len(routes)%len(drivers)],estado='ENTREGADA',created_at=dt(d,13),updated_at=dt(d,18)))
        add(R,routes)
        add(RP,[RP(ruta=r,pedido=o,fecha_hora_estado=dt(o.fecha,18),created_at=dt(o.fecha,13),updated_at=dt(o.fecha,18)) for r,group in zip(routes,route_groups) for o in group])
        note(f'Logistica: {len(routes)} rutas, {sum(map(len,route_groups))} entregas')
        # Historial IoT aislado. No se modifican Estanque, Sensor, reglas ni actuadores.
        # Las alertas son históricas y cerradas; no se publican mensajes MQTT.
        iot_days=(end-IOT_START).days+1
        alerts=[]; events=[]
        level_sensor=next(s for s,k in channels if k=='nivel')
        for i in range(iot_days):
            d=IOT_START+timedelta(days=i)
            if i%3==0:
                alerts.append(A(sensor=level_sensor,mensaje='[SIM] Nivel bajo durante ciclo historico',severidad='WARNING',atendida=True,activa=False,created_at=dt(d,10),updated_at=dt(d,11)))
            if i%7==0:
                events.append(E(titulo='[SIM] Revision de planta',descripcion='Evento sintetico de demostracion; no es una mantencion real.',**stamp(dt(d,8))))
        add(A,alerts); add(E,events)
        remainder=target-sum(counts.values())
        check(remainder>100,'El objetivo es inferior al volumen comercial generado.')
        raw_count=remainder//5; normalized_count=remainder-raw_count
        span=int((dt(end+timedelta(days=1))-dt(IOT_START)).total_seconds())
        def sample_time(i,n):
            return dt(IOT_START)+timedelta(seconds=int((i+.5)*span/n))
        def level(when):
            hour=when.hour+when.minute/60
            return max(8,min(97,round(55+34*math.sin((hour-6)*math.pi/3.7)+rng.gauss(0,2),2)))
        def flush(model, iterable):
            batch=[]
            for obj in iterable:
                batch.append(obj)
                if len(batch)>=2000: add(model,batch); batch=[]
            add(model,batch)
        ir_sensor=next((s for s,k in channels if k=='ir'),None)
        ir_times=[]
        if ir_sensor:
            for d in sorted(daily):
                if d<IOT_START: continue
                q=sum(daily[d].values())
                ir_times.extend(dt(d,8)+timedelta(seconds=int((i+.5)*36000/q)) for i in range(q))
        dense=[(s,k) for s,k in channels if k!='ir']
        dense_count=normalized_count-len(ir_times)
        check(dense_count>0,'Objetivo IoT insuficiente')
        def normal_rows():
            for when in ir_times:
                yield LS(sensor=ir_sensor,fecha_hora=when,valor=Decimal(1),calidad='SIMULADO',severidad='INFO',**stamp(when))
            for i in range(dense_count):
                s,k=dense[i%len(dense)]
                when=sample_time(i,dense_count)
                value=level(when) if k=='nivel' else round(7.05+rng.gauss(0,.18),2)
                severity='WARNING' if k=='nivel' and value<20 else 'CRITICA' if k=='nivel' and value>95 else 'INFO'
                yield LS(sensor=s,fecha_hora=when,valor=Decimal(str(value)),calidad='SIMULADO',severidad=severity,**stamp(when))
        def raw_rows():
            # Una muestra cruda próxima por cada detección IR; restantes en reposo.
            event_idx={min(raw_count-1,max(0,int((w-dt(IOT_START)).total_seconds()*raw_count/span))) for w in ir_times}
            for i in range(raw_count):
                when=sample_time(i,raw_count)
                yield Raw(sensor_id=TAG+'-ESP32',nivel_cm=None,ir_estado=0 if i in event_idx else 1,ph=None,timestamp=when,**stamp(when))
        flush(LS,normal_rows()); flush(Raw,raw_rows())
        check(sum(counts.values())==target,'Cantidad final inesperada')
        check(list(SP.objects.order_by('pk').values_list('pk','cantidad'))==stock_original,'El stock comercial existente cambió durante la operación')
        # Verificar volúmenes mensuales entregados y conciliación de producción.
        actual=defaultdict(Counter)
        for d,qs in daily.items(): actual[(d.year,d.month)].update(qs)
        check(all(all(actual[k][pid]==q for pid,q in v.items()) for k,v in monthly_targets.items()),'Descuadre de ventas mensuales')
        print('VENTAS ENTREGADAS 2026 (unidades):')
        for (y,m),v in sorted(actual.items()):
            if y==2026: print(f'{y}-{m:02d}: 10L={v[13]+v[16]} 20L={v[12]+v[17]} nuevos10={v[16]} nuevos20={v[17]} total={sum(v.values())}')
        # Consultar los registros escritos dentro de la transacción.
        check(P.objects.filter(numero__startswith=TAG).count()==n_orders,'Conteo de pedidos incorrecto')
        check(not P.objects.filter(numero__startswith=TAG).exclude(sector_entrega_id=SECTOR_NORTE_ID).exists(),'Pedido fuera del sector norte')
        check(not C.objects.filter(email__endswith='@sanmiguel-demo.invalid',nombre__startswith='[SIM]').exclude(sector_entrega_id=SECTOR_NORTE_ID).exists(),'Cliente fuera del sector norte')
        check(S.objects.get(pk=SECTOR_NORTE_ID).recargo_delivery==DELIVERY,'Tarifa delivery incorrecta')
        check(RP.objects.filter(pedido__numero__startswith=TAG).count()==sum(o.estado=='ENTREGADO' for o in orders),'Conteo de entregas incorrecto')
        # Comprobar totales usando una agregación real de PostgreSQL.
        from django.db.models import F, DecimalField, ExpressionWrapper
        subtotal=ExpressionWrapper(F('detalles__cantidad')*F('detalles__precio_unitario'),output_field=DecimalField(max_digits=14,decimal_places=2))
        check(not P.objects.filter(numero__startswith=TAG).annotate(calculado=Sum(subtotal)).exclude(total=F('calculado')).exists(),'Totales de pedidos no cuadran')
        with connection.cursor() as c:
            c.execute('SET CONSTRAINTS ALL IMMEDIATE')
        print('\nREGISTROS NUEVOS POR TABLA:')
        for name,n in sorted(counts.items()): print(f'{name:40s} {n:>10,}')
        print('TOTAL:',sum(counts.values()),flush=True)
        if args.prueba:
            transaction.set_rollback(True)
            note('PRUEBA CORRECTA: transaccion revertida. No se guardaron filas. Las secuencias pueden avanzar.')
    if args.aplicar: note('POBLACION CONFIRMADA. Datos SIMULADOS solo en '+DB)

if __name__=='__main__':
    main()
