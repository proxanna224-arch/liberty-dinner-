# Liberty Diner — Requerimientos

## Actores
- RF-01 Autenticación y sesión por rol.
- RF-02 Catálogo de productos.
- RF-03 Alta de orden con cantidades y notas.
- RF-04 Cálculo automático del total.
- RF-05 Registro exclusivo de Efectivo, Tarjeta o Transferencia.
- RF-06 Generación de ticket cliente y supervisor.
- RF-07 Envío de orden a cocina.
- RF-08 Inicio de preparación.
- RF-09 Finalización y notificación mediante cambio de estado.
- RF-10 Entrega por administrador y retiro de pendientes.
- RF-11 Historial y ventas por día/periodo.
- RF-12 Persistencia en SQLite.
- RF-13 Validaciones y control de permisos.
- RF-14 Trazabilidad temporal de estados.

## Reglas
1. No se procesan pagos reales.
2. Una orden requiere al menos un producto.
3. Cantidad válida: 1 a 99 por línea.
4. El precio se toma del catálogo del servidor; el navegador no decide el importe final.
5. Solo cocina puede iniciar/finalizar preparación.
6. Solo administrador puede registrar, cobrar y entregar.
7. Una orden solo puede avanzar Pendiente → En preparación → Lista → Entregada.
