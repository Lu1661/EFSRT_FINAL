"""Contrasta MySQL con las ocho tablas y los campos del informe de fases 1 y 2."""
from sqlalchemy import inspect, select

from libreria.datos.modelos import Producto
from test_mysql import login, post


def test_ocho_tablas_y_campos_del_documento_sin_campos_extra(app, mysql_engine):
    expected = {
        'usuario': {'id', 'nombre', 'usuario', 'password_hash', 'rol', 'activo'},
        'producto': {'id', 'codigo', 'nombre', 'categoria', 'precio', 'stock', 'stock_minimo', 'temporada_escolar'},
        'cliente': {'id', 'nombre', 'tipo', 'telefono'},
        'proveedor': {'id', 'nombre', 'contacto'},
        'proveedor_producto': {'proveedor_id', 'producto_id'},
        'venta': {'id', 'fecha', 'total', 'usuario_id', 'cliente_id'},
        'detalle_venta': {'id', 'venta_id', 'producto_id', 'cantidad', 'precio_unitario', 'subtotal'},
        'movimiento_stock': {'id', 'producto_id', 'usuario_id', 'fecha', 'cantidad_anterior', 'cantidad_nueva', 'motivo'},
    }
    database = inspect(mysql_engine)
    assert set(database.get_table_names()) == set(expected)
    for table, columns in expected.items():
        assert {column['name'] for column in database.get_columns(table)} == columns, table
    for table, field in [('producto', 'precio'), ('venta', 'total'),
                         ('detalle_venta', 'precio_unitario'), ('detalle_venta', 'subtotal')]:
        column = next(row for row in database.get_columns(table) if row['name'] == field)
        assert (column['type'].precision, column['type'].scale) == (10, 2)
    assert database.get_pk_constraint('proveedor_producto')['constrained_columns'] == ['proveedor_id', 'producto_id']


def test_busqueda_parametrizada_y_texto_escapado_en_productos(app):
    public, admin = app.test_client(), app.test_client()
    assert public.get('/api/catalogo/productos', query_string={'q': "' OR 1=1 --"}).json['total'] == 0
    assert login(admin, 'admin').status_code == 200
    name = '<script>alert("prueba")</script>'
    response = post(admin, '/administrador', codigo='XSS-QA', nombre=name, categoria='Libros',
                    precio='3.00', stock='1', stock_minimo='5')
    assert response.status_code == 200
    assert name not in response.get_data(as_text=True)
    assert '&lt;script&gt;' in response.get_data(as_text=True)
    assert public.get('/api/catalogo/productos?q=XSS-QA').json['productos'][0]['nombre'] == name
    with app.extensions['db_sessions']() as db:
        assert db.scalar(select(Producto).where(Producto.codigo == 'L-TEST')) is not None
