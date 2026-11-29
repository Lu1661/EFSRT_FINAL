"""Tres casos ficticios relacionados; carga manual y sin duplicados."""
import json

from sqlalchemy import select

from ..config import mysql_config
from ..datos.conexion import conectar, sesiones
from ..datos.modelos import Cliente, DetalleVenta, Producto, Proveedor, Usuario, Venta
from .reglas import ReglaError
from .servicios import guardar_cliente, guardar_producto, guardar_proveedor, registrar_venta


CASOS = (
    dict(codigo='EJ-LIB-001', producto='Pack de cuentos infantiles (demo)', categoria='Libros',
         precio='25.00', stock=10, cantidad=2, cliente='Ana Escolar (demo)', tipo='Minorista',
         proveedor='Editorial Aula (demo)'),
    dict(codigo='EJ-UTI-002', producto='Cuaderno universitario A4 (demo)', categoria='Útiles',
         precio='8.00', stock=6, cantidad=2, cliente='Colegio Horizonte (demo)', tipo='Mayorista',
         proveedor='Distribuidora Papel Escolar (demo)'),
    dict(codigo='EJ-ART-003', producto='Set de colores x 12 (demo)', categoria='Útiles',
         precio='12.00', stock=3, cantidad=3, cliente='Taller Arte Joven (demo)', tipo='Mayorista',
         proveedor='Suministros Color y Arte (demo)'),
)


def cargar_ejemplos(db):
    """El llamador controla la transaccion. Nunca modifica registros anteriores."""
    presentes = list(db.scalars(select(Producto).where(Producto.codigo.in_([c['codigo'] for c in CASOS]))))
    clientes = list(db.scalars(select(Cliente).where(Cliente.nombre.in_([c['cliente'] for c in CASOS]))))
    proveedores = list(db.scalars(select(Proveedor).where(Proveedor.nombre.in_([c['proveedor'] for c in CASOS]))))
    if presentes or clientes or proveedores:
        if len(presentes) == len(clientes) == len(proveedores) == 3:
            for caso in CASOS:
                producto = next(p for p in presentes if p.codigo == caso['codigo'])
                cliente = next(c for c in clientes if c.nombre == caso['cliente'])
                proveedor = next(p for p in proveedores if p.nombre == caso['proveedor'])
                venta = db.scalar(select(Venta.id).join(DetalleVenta).where(
                    Venta.cliente_id == cliente.id, DetalleVenta.producto_id == producto.id))
                if producto not in proveedor.productos or venta is None:
                    raise ReglaError('Los ejemplos existentes no están completos; se conservaron sin cambios.')
            return dict(creados=False, productos=0, clientes=0, proveedores=0, ventas=0)
        raise ReglaError('Hay nombres o códigos de ejemplo existentes; se conservaron sin cambios.')
    vendedor = db.scalar(select(Usuario).where(Usuario.rol == 'Vendedor', Usuario.activo.is_(True)).order_by(Usuario.id))
    if vendedor is None:
        raise ReglaError('Se necesita un vendedor activo para las ventas de ejemplo.')
    for caso in CASOS:
        producto = guardar_producto(db, dict(codigo=caso['codigo'], nombre=caso['producto'],
            categoria=caso['categoria'], precio=caso['precio'], stock=caso['stock'], stock_minimo=5,
            temporada_escolar=True))
        db.flush()
        guardar_proveedor(db, dict(nombre=caso['proveedor'], contacto='Contacto ficticio de demostración'), [producto.id])
        cliente, _ = guardar_cliente(db, dict(nombre=caso['cliente'], tipo=caso['tipo'], telefono=''))
        registrar_venta(db, [dict(id=producto.id, cantidad=caso['cantidad'])], cliente.id, vendedor.id)
    db.flush()
    return dict(creados=True, productos=3, clientes=3, proveedores=3, ventas=3)


def main():
    engine = conectar(mysql_config().url())
    try:
        with sesiones(engine).begin() as db:
            resultado = cargar_ejemplos(db)
        print(json.dumps(resultado, ensure_ascii=False))
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
