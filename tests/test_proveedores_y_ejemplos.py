import pytest
from sqlalchemy import func, select

from libreria.datos.modelos import Cliente, DetalleVenta, Producto, Proveedor, ProveedorProducto, Venta
from libreria.negocio.ejemplos import CASOS, cargar_ejemplos
from libreria.negocio.reglas import ReglaError
from test_mysql import login, post, token_csrf


def test_modal_proveedor_preserva_relaciones_y_alta_en_blanco(app):
    client = app.test_client()
    login(client, 'admin')
    assert post(client, '/administrador/proveedores', nombre='Proveedor prueba', contacto='Original', producto_id='1').status_code == 200
    with app.extensions['db_sessions']() as db:
        ident = db.scalar(select(Proveedor.id))
    csrf = token_csrf(client, '/administrador/proveedores')
    datos = dict(nombre='Proveedor revisado', contacto='Actualizado', producto_id=['1', '2'])
    response = client.post(f'/administrador/proveedores/{ident}', json=datos, headers={'X-CSRFToken': csrf})
    assert response.status_code == 200
    with app.extensions['db_sessions']() as db:
        proveedor = db.get(Proveedor, ident)
        assert (proveedor.nombre, proveedor.contacto) == ('Proveedor revisado', 'Actualizado')
        assert {p.id for p in proveedor.productos} == {1, 2}
    html = client.get(f'/administrador/proveedores/{ident}').get_data(as_text=True)
    assert '<h2>Nuevo proveedor</h2>' in html and 'data-provider-auto-open' in html
    assert client.post(f'/administrador/proveedores/{ident}', json=datos).status_code == 400
    assert client.post(f'/administrador/proveedores/{ident}', json={**datos, 'producto_id': '1'}, headers={'X-CSRFToken': csrf}).status_code == 400
    assert client.post(f'/administrador/proveedores/{ident}', json={**datos, 'producto_id': ['999999']}, headers={'X-CSRFToken': csrf}).status_code == 400
    assert client.post(f'/administrador/proveedores/{ident}', json={**datos, 'producto_id': [1, 2]}, headers={'X-CSRFToken': csrf}).status_code == 200
    client = app.test_client()
    login(client, 'vendedor')
    csrf = token_csrf(client, '/vendedor')
    assert client.post(f'/administrador/proveedores/{ident}', json=datos, headers={'X-CSRFToken': csrf}).status_code == 403


def test_ejemplos_correlacionados_sin_duplicar_ni_alterar_productos_previos(app):
    with app.extensions['db_sessions'].begin() as db:
        antes = [(p.id, p.stock, p.nombre) for p in db.scalars(select(Producto).order_by(Producto.id))]
        assert cargar_ejemplos(db) == dict(creados=True, productos=3, clientes=3, proveedores=3, ventas=3)
    with app.extensions['db_sessions'].begin() as db:
        assert cargar_ejemplos(db)['creados'] is False
        assert db.scalar(select(func.count(Venta.id))) == 3
        assert db.scalar(select(func.count(ProveedorProducto.producto_id))) == 3
        assert [(db.get(Producto, ident).id, db.get(Producto, ident).stock, db.get(Producto, ident).nombre) for ident, _, _ in antes] == antes
        for caso in CASOS:
            producto = db.scalar(select(Producto).where(Producto.codigo == caso['codigo']))
            cliente = db.scalar(select(Cliente).where(Cliente.nombre == caso['cliente']))
            proveedor = db.scalar(select(Proveedor).where(Proveedor.nombre == caso['proveedor']))
            venta = db.scalar(select(Venta).where(Venta.cliente_id == cliente.id))
            assert producto in proveedor.productos
            assert producto.stock == caso['stock'] - caso['cantidad']
            assert venta.detalles[0].producto_id == producto.id
            assert venta.total == producto.precio * caso['cantidad']
        assert db.scalar(select(func.count(DetalleVenta.id))) == 3


def test_ejemplos_parciales_se_conservan_sin_agregar_otros(app):
    with app.extensions['db_sessions'].begin() as db:
        db.add(Cliente(nombre=CASOS[0]['cliente'], tipo='Minorista'))
    with app.extensions['db_sessions'].begin() as db:
        with pytest.raises(ReglaError):
            cargar_ejemplos(db)
        assert db.scalar(select(func.count(Producto.id))) == 2
        assert db.scalar(select(func.count(Venta.id))) == 0
