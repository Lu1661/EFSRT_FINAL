"""Control de stock/minimo, historial y edicion aislada del alta de productos."""
import pytest
from playwright.sync_api import expect
from sqlalchemy import func, select

from libreria.datos.modelos import MovimientoStock, Producto
from libreria.negocio import consultas
from test_mysql import login, post, token_csrf
from test_navegador import entrar
from test_revision_final import revision_browser


@pytest.mark.parametrize('estado, esperados', [('', {1, 2, 3}), ('normal', {1}), ('bajo', {2}), ('agotado', {3})])
def test_filtro_estado_incluye_productos_sin_ajustes_y_minimo_exacto(app, estado, esperados):
    with app.extensions['db_sessions'].begin() as db:
        db.get(Producto, 2).stock = 5
        db.add(Producto(id=3, codigo='CERO', nombre='Producto agotado', categoria='Libros',
                        precio='3.00', stock=0, stock_minimo=5))
    with app.extensions['db_sessions']() as db:
        filas, total, _ = consultas.ajustes_actuales(db, estado=estado, incluir_historial=False)
        assert {producto.id for producto, _ in filas} == esperados
        assert total == len(esperados)
        assert all(movimiento is None for _, movimiento in filas)
    client = app.test_client()
    login(client, 'admin')
    response = client.get('/administrador/ajuste', query_string=dict(estado=estado, motivo='Filtro retirado'))
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'name="motivo"' not in html
    assert {ident for ident in (1, 2, 3) if f'data-stock-row="{ident}"' in html} == esperados


def guardar_ajuste(client, **cambios):
    csrf = token_csrf(client, '/administrador/ajuste')
    datos = dict(producto_id=1, cantidad=6, stock_minimo=8, stock_anterior=6, minimo_anterior=5, motivo='Conteo físico')
    return client.post('/administrador/ajuste', json={**datos, **cambios}, headers={'X-CSRFToken': csrf})


def test_actualizar_minimo_conserva_historial_y_pedido_por_proveedor(app):
    client = app.test_client()
    login(client, 'admin')
    assert post(client, '/administrador/proveedores', nombre='Proveedor asociado', contacto='Contacto', producto_id='1').status_code == 200
    assert guardar_ajuste(client).status_code == 200
    with app.extensions['db_sessions']() as db:
        product = db.get(Producto, 1)
        first = db.scalar(select(MovimientoStock))
        assert (product.stock, product.stock_minimo) == (6, 8)
        assert (first.cantidad_anterior, first.cantidad_nueva, first.usuario_id) == (6, 6, 1)
        assert 'Mínimo 5 → 8' in first.motivo and 'Conteo físico' in first.motivo
    assert 'Proveedor asociado,Contacto,L-TEST,Matemática del colegio,6,26' in client.get('/administrador/alertas?exportar=1').get_data(as_text=True)
    assert guardar_ajuste(client, cantidad=4, minimo_anterior=8, motivo='Merma').status_code == 200
    with app.extensions['db_sessions']() as db:
        rows, total, historial = consultas.ajustes_actuales(db, 'L-TEST', 1, 'bajo')
        assert total == 1 and len(historial[1]) == 2
        assert rows[0][1].motivo == 'Merma'
        assert consultas.ajustes_actuales(db, 'L-TEST', 1, 'normal')[1] == 0
        assert consultas.ajustes_actuales(db, '', 2, '')[1] == 0


@pytest.mark.parametrize('datos', [dict(cantidad=-1), dict(stock_minimo=0), dict(stock_minimo='1.5'),
                                  dict(motivo=''), dict(stock_minimo=5), dict(stock_anterior=2),
                                  dict(minimo_anterior=2)])
def test_ajuste_invalido_o_desactualizado_no_altera_datos(app, datos):
    client = app.test_client()
    login(client, 'admin')
    assert guardar_ajuste(client, **datos).status_code == 400
    with app.extensions['db_sessions']() as db:
        assert (db.get(Producto, 1).stock, db.get(Producto, 1).stock_minimo) == (6, 5)
        assert db.scalar(select(func.count(MovimientoStock.id))) == 0


def test_editar_producto_no_modifica_stock_ni_minimo(app):
    client = app.test_client()
    login(client, 'admin')
    csrf = token_csrf(client, '/administrador')
    response = client.post('/administrador/productos/1', json=dict(codigo='L-TEST', nombre='Libro editado',
        categoria='Libros', precio='12.99', temporada_escolar=False, stock=999, stock_minimo=999), headers={'X-CSRFToken': csrf})
    assert response.status_code == 200
    with app.extensions['db_sessions']() as db:
        obj = db.get(Producto, 1)
        assert (obj.nombre, str(obj.precio), obj.temporada_escolar) == ('Libro editado', '12.99', False)
        assert (obj.stock, obj.stock_minimo) == (6, 5)
    html = client.get('/administrador/productos/1').get_data(as_text=True)
    assert 'data-product-auto-open' in html and '<h2>Nuevo producto</h2>' in html


@pytest.mark.parametrize('width', [1440, 390, 320])
def test_modal_producto_y_tabla_de_ajustes(app, revision_browser, width):
    browser, origin = revision_browser
    page = browser.new_page(viewport={'width':width,'height':900}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    entrar(page, origin, 'admin')
    page.get_by_label('Nombre o código', exact=True).fill('L-TEST')
    results = page.locator('#productos-resultados')
    expect(results).not_to_contain_text('Lápiz escolar')
    results.get_by_role('button', name='Editar', exact=True).click()
    dialog = page.get_by_role('dialog', name='Editar producto')
    expect(dialog).to_be_visible()
    expect(page.locator('#form-producto input[name=codigo]')).to_have_value('')
    assert dialog.locator('input[name=stock], input[name=stock_minimo]').count() == 0
    dialog.get_by_label('Nombre del producto', exact=True).fill('Libro editado')
    dialog.get_by_label('Precio del producto (S/)', exact=True).fill('12.99')
    dialog.get_by_role('button', name='Guardar cambios').click()
    expect(dialog).not_to_be_visible()
    expect(results).to_contain_text('Libro editado')
    expect(page.locator('#form-producto input[name=nombre]')).to_have_value('')
    assert page.get_by_role('link', name='Ajustar stock', exact=True).count() == 0
    page.goto(origin + '/administrador/ajuste')
    assert page.get_by_role('heading', name='Registrar ajuste', exact=True).count() == 0
    page.get_by_label('Producto', exact=True).fill('L-TEST')
    row = page.locator('[data-stock-row="1"]')
    expect(page.locator('#ajustes-resultados')).not_to_contain_text('Lápiz escolar')
    row.get_by_label('Nuevo mínimo de Libro editado', exact=True).fill('8')
    row.get_by_role('button', name='Guardar', exact=True).click()
    page.locator('.swal2-cancel').click()
    with app.extensions['db_sessions']() as db:
        assert db.get(Producto, 1).stock_minimo == 5
        assert db.scalar(select(func.count(MovimientoStock.id))) == 0
    row.get_by_role('button', name='Guardar', exact=True).click()
    page.get_by_role('textbox', name='Motivo del ajuste', exact=True).fill('Conteo físico')
    page.locator('.swal2-confirm').click()
    expect(row.locator('td[data-label="Mínimo"]')).to_have_text('8')
    expect(row.locator('td[data-label="Estado"]')).to_contain_text('Stock bajo')
    assert row.locator('td[data-label="Motivo"]').count() == 0
    assert page.get_by_text('Ver historial', exact=True).count() == 0
    row.get_by_label('Nuevo stock de Libro editado', exact=True).fill('4')
    row.get_by_role('button', name='Guardar', exact=True).click()
    page.get_by_role('textbox', name='Motivo del ajuste', exact=True).fill('Merma')
    page.locator('.swal2-confirm').click()
    expect(row.locator('td[data-label="Stock"]')).to_have_text('4')
    with app.extensions['db_sessions']() as db:
        movimientos = list(db.scalars(select(MovimientoStock).order_by(MovimientoStock.id)))
        assert len(movimientos) == 2
        assert 'Conteo físico' in movimientos[0].motivo and movimientos[1].motivo == 'Merma'
    assert page.locator('#buscar-ajustes [name=motivo]').count() == 0
    page.get_by_label('Estado del stock', exact=True).select_option('normal')
    expect(page.locator('#ajustes-resultados')).to_contain_text('No se encontraron productos')
    page.get_by_label('Estado del stock', exact=True).select_option('bajo')
    expect(row).to_be_visible()
    page.get_by_label('Usuario del ajuste', exact=True).select_option('2')
    expect(page.locator('#ajustes-resultados')).to_contain_text('No se encontraron productos')
    page.get_by_label('Usuario del ajuste', exact=True).select_option('1')
    expect(row).to_be_visible()
    assert page.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
    page.goto(origin + '/administrador/alertas')
    expect(page.get_by_role('heading', name='Alertas', exact=True)).to_be_visible()
    expect(page.get_by_role('heading', name='Pedido sugerido por proveedor', exact=True)).to_be_visible()
    assert not errors, errors
