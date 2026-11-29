"""Regresiones de filtros automaticos, formularios y edicion de clientes."""
import pytest
from playwright.sync_api import expect
from sqlalchemy import func, select

from libreria.datos.modelos import Cliente, Producto, Proveedor, Venta
from libreria.negocio.servicios import registrar_venta
from libreria.negocio.reglas import hoy
from test_mysql import login, token_csrf
from test_navegador import entrar
from test_revision_final import revision_browser


def preparar_clientes(app):
    with app.extensions['db_sessions'].begin() as db:
        db.add_all([Cliente(id=1, nombre='Cliente Uno', tipo='Mayorista', telefono='999999999'),
                    Cliente(id=2, nombre='Cliente Dos', tipo='Minorista', telefono='888888888')])


@pytest.mark.parametrize('usuario', ['admin', 'vendedor'])
def test_editar_cliente_conserva_venta_e_historial(app, usuario):
    preparar_clientes(app)
    with app.extensions['db_sessions'].begin() as db:
        sale, _ = registrar_venta(db, [{'id': 1, 'cantidad': 1}], 1, 2)
        ident = sale.id
    client = app.test_client()
    login(client, usuario)
    csrf = token_csrf(client, '/clientes')
    response = client.post('/clientes/1', json={'nombre': 'Cliente actualizado', 'tipo': 'Minorista',
                          'telefono': '+51 977 123 456'}, headers={'X-CSRFToken': csrf})
    assert response.status_code == 200
    assert response.json['cliente']['telefono'] == '977123456'
    assert 'Cliente actualizado' in client.get('/clientes/1').get_data(as_text=True)
    with app.extensions['db_sessions']() as db:
        assert db.get(Venta, ident).cliente_id == 1
        assert db.scalar(select(func.count(Cliente.id))) == 2
        assert db.get(Cliente, 1).tipo == 'Minorista'


@pytest.mark.parametrize('cambio', [dict(nombre=''), dict(tipo='No existe'), dict(telefono='invalido'),
                                  dict(nombre='Cliente Dos'), dict(telefono='+51888888888')])
def test_edicion_invalida_no_modifica_cliente(app, cambio):
    preparar_clientes(app)
    client = app.test_client()
    login(client, 'vendedor')
    csrf = token_csrf(client, '/clientes')
    datos = dict(nombre='Cliente Uno', tipo='Mayorista', telefono='999999999')
    response = client.post('/clientes/1', json={**datos, **cambio}, headers={'X-CSRFToken': csrf})
    assert response.status_code == 400
    with app.extensions['db_sessions']() as db:
        obj = db.get(Cliente, 1)
        assert (obj.nombre, obj.tipo, obj.telefono) == ('Cliente Uno', 'Mayorista', '999999999')


def test_edicion_exige_sesion_y_csrf_y_permite_guardar_sin_cambios(app):
    preparar_clientes(app)
    client = app.test_client()
    csrf = token_csrf(client, '/login')
    datos = dict(nombre='Cliente Uno', tipo='Mayorista', telefono='999999999')
    assert client.post('/clientes/1', json=datos, headers={'X-CSRFToken': csrf}).status_code == 401
    login(client, 'admin')
    assert client.post('/clientes/1', json=datos).status_code == 400
    csrf = token_csrf(client, '/clientes')
    assert client.post('/clientes/1', json=datos, headers={'X-CSRFToken': csrf}).status_code == 200
    assert client.post('/clientes/9999', json=datos, headers={'X-CSRFToken': csrf}).status_code == 404


@pytest.mark.parametrize('width', [1440, 390, 320])
def test_filtros_modal_y_proveedores_sin_checks(app, revision_browser, width):
    preparar_clientes(app)
    with app.extensions['db_sessions'].begin() as db:
        db.add_all(Producto(codigo=f'QA-{i:02}', nombre=f'Producto QA {i:02}', categoria='Libros',
                           precio='2.00', stock=8, stock_minimo=5) for i in range(26))
        registrar_venta(db, [{'id': 1, 'cantidad': 1}], 1, 2)
    browser, origin = revision_browser
    seller = browser.new_page(viewport={'width':width,'height':900}, reduced_motion='reduce')
    errors = []
    seller.on('pageerror', lambda error: errors.append(str(error)))
    entrar(seller, origin, 'vendedor')
    seller.goto(origin + '/clientes')
    assert seller.get_by_role('link', name='+ Nuevo cliente', exact=True).count() == 0
    assert seller.get_by_role('link', name='Cliente Uno', exact=True).count() == 0
    assert seller.locator('#nuevo-cliente').bounding_box()['y'] < seller.locator('#clientes-resultados').bounding_box()['y']
    draft = seller.locator('#nuevo-cliente').get_by_label('Nombre', exact=True)
    draft.fill('Borrador conservado')
    search = seller.get_by_label('Nombre o teléfono', exact=True)
    search.fill('Cliente U')
    search.fill('Cliente Uno')
    results = seller.locator('#clientes-resultados')
    expect(results).to_contain_text('Cliente Uno')
    expect(results).not_to_contain_text('Cliente Dos')
    expect(search).to_be_focused()
    expect(draft).to_have_value('Borrador conservado')
    results.get_by_role('button', name='Editar', exact=True).click()
    dialog = seller.get_by_role('dialog', name='Editar cliente')
    expect(dialog).to_be_visible()
    dialog.get_by_label('Nombre del cliente', exact=True).fill('Cliente Uno editado')
    dialog.get_by_label('Teléfono del cliente', exact=True).fill('no valido')
    dialog.get_by_role('button', name='Guardar cambios').click()
    expect(dialog.locator('[data-client-error]')).to_be_visible()
    dialog.get_by_label('Teléfono del cliente', exact=True).fill('977123456')
    dialog.get_by_role('button', name='Guardar cambios').click()
    expect(dialog).not_to_be_visible()
    expect(results).to_contain_text('Cliente Uno editado')
    expect(draft).to_have_value('Borrador conservado')
    results.get_by_role('button', name='Editar', exact=True).click()
    dialog.get_by_label('Nombre del cliente', exact=True).fill('No guardar')
    dialog.get_by_role('button', name='Cancelar', exact=True).click()
    results.get_by_role('button', name='Editar', exact=True).click()
    expect(dialog.get_by_label('Nombre del cliente', exact=True)).to_have_value('Cliente Uno editado')
    assert seller.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
    dialog.get_by_role('button', name='Cerrar edición de cliente').click()
    results.get_by_role('link', name='Ver historial').click()
    expect(seller.get_by_role('heading', name='Historial de compras')).to_be_visible()

    admin = browser.new_page(viewport={'width':width,'height':900}, reduced_motion='reduce')
    admin.on('pageerror', lambda error: errors.append(str(error)))
    entrar(admin, origin, 'admin')
    assert admin.get_by_role('link', name='+ Nuevo producto', exact=True).count() == 0
    assert admin.locator('#form-producto').bounding_box()['y'] < admin.locator('#productos-resultados').bounding_box()['y']
    admin.locator('#form-producto').get_by_label('Código', exact=True).fill('BORRADOR')
    query = admin.get_by_label('Nombre o código', exact=True)
    query.fill('U-TEST')
    products = admin.locator('#productos-resultados')
    expect(products).to_contain_text('Lápiz escolar')
    expect(products).not_to_contain_text('Matemática del colegio')
    expect(admin.locator('#form-producto').get_by_label('Código', exact=True)).to_have_value('BORRADOR')
    query.fill('')
    expect(products.get_by_role('link', name='Siguiente', exact=True)).to_be_visible()
    products.get_by_role('link', name='Siguiente', exact=True).click()
    expect(products).to_contain_text('Página 2 de 2')
    query.fill('L-TEST')
    expect(products).to_contain_text('Matemática del colegio')
    expect(products).not_to_contain_text('Página 2')
    products.get_by_role('button', name='Editar', exact=True).click()
    product_dialog = admin.get_by_role('dialog', name='Editar producto')
    expect(product_dialog).to_be_visible()
    product_dialog.get_by_label('Nombre del producto', exact=True).fill('Matemática revisada')
    product_dialog.get_by_role('button', name='Guardar cambios', exact=True).click()
    expect(product_dialog).not_to_be_visible()
    expect(admin.locator('#productos-resultados')).to_contain_text('Matemática revisada')
    expect(admin.locator('#form-producto').get_by_label('Código', exact=True)).to_have_value('BORRADOR')

    admin.goto(origin + '/administrador/proveedores')
    assert admin.get_by_role('link', name='+ Nuevo proveedor', exact=True).count() == 0
    assert admin.locator('#form-proveedor input[type=checkbox]').count() == 0
    assert admin.locator('#form-proveedor').bounding_box()['y'] < admin.locator('#proveedores-resultados').bounding_box()['y']
    admin.get_by_label('Nombre', exact=True).fill('Proveedor simplificado')
    admin.get_by_label('Contacto', exact=True).fill('Contacto inicial')
    admin.locator('#form-proveedor .provider-products summary').click()
    picker = admin.locator('#form-proveedor').get_by_label('Buscar productos para asociar', exact=True)
    picker.fill('U-TEST')
    admin.locator('#form-proveedor [data-picker-results]').get_by_role('button', name='U-TEST · Lápiz escolar', exact=True).click()
    expect(admin.locator('#form-proveedor [data-selected-count]')).to_contain_text('1 seleccionados')
    admin.get_by_role('button', name='Guardar proveedor').click()
    providers = admin.locator('#proveedores-resultados')
    expect(providers).to_contain_text('Proveedor simplificado')
    admin.locator('#form-proveedor').get_by_label('Nombre', exact=True).fill('Borrador proveedor')
    providers.get_by_role('button', name='Editar', exact=True).click()
    provider_dialog = admin.get_by_role('dialog', name='Editar proveedor')
    expect(provider_dialog).to_be_visible()
    provider_dialog.locator('.provider-products summary').click()
    expect(provider_dialog.locator('[data-selected-count]')).to_contain_text('1 seleccionados')
    expect(provider_dialog.locator('[data-picker-selected]')).to_contain_text('U-TEST · Lápiz escolar')
    provider_dialog.get_by_label('Contacto del proveedor', exact=True).fill('Contacto actualizado')
    provider_dialog.get_by_role('button', name='Guardar cambios').click()
    expect(provider_dialog).not_to_be_visible()
    expect(providers).to_contain_text('Contacto actualizado')
    expect(admin.locator('#form-proveedor').get_by_label('Nombre', exact=True)).to_have_value('Borrador proveedor')
    providers.get_by_role('button', name='Editar', exact=True).click()
    provider_dialog.get_by_label('Contacto del proveedor', exact=True).fill('No guardar')
    provider_dialog.get_by_role('button', name='Cancelar', exact=True).click()
    providers.get_by_role('button', name='Editar', exact=True).click()
    expect(provider_dialog.get_by_label('Contacto del proveedor', exact=True)).to_have_value('Contacto actualizado')
    provider_dialog.get_by_role('button', name='Cerrar edición de proveedor').click()
    assert 'Proveedor simplificado,Contacto actualizado,U-TEST' in admin.request.get(origin + '/administrador/alertas?exportar=1').text()
    admin.get_by_label('Buscar proveedor', exact=True).fill('sin coincidencia')
    expect(providers).to_contain_text('No se encontraron proveedores.')
    admin.get_by_label('Buscar proveedor', exact=True).fill('simplificado')
    expect(providers).to_contain_text('Proveedor simplificado')
    admin.goto(origin + '/administrador/usuarios')
    admin.get_by_label('Buscar usuario', exact=True).fill('vendedor')
    expect(admin.locator('#usuarios-resultados')).to_contain_text('Vendedor de prueba')
    expect(admin.locator('#usuarios-resultados')).not_to_contain_text('Admin de prueba')
    admin.goto(origin + '/ventas')
    admin.locator('select[name=usuario]').select_option('1')
    expect(admin.locator('#historial-resultados')).to_contain_text('No hay ventas')
    admin.locator('select[name=usuario]').select_option('2')
    expect(admin.locator('#historial-resultados')).to_contain_text('Cliente Uno editado')
    admin.goto(origin + '/administrador/reportes?periodo=mes&fecha=2020-01-01')
    admin.get_by_label('Fecha de referencia', exact=True).fill(hoy().isoformat())
    expect(admin.locator('#reportes-resultados canvas')).to_be_visible()
    admin.wait_for_function("() => !!window.Chart?.getChart(document.querySelector('canvas'))")
    expect(admin.get_by_role('link', name='Exportar CSV')).to_have_attribute('href', f'/administrador/reportes?periodo=mes&fecha={hoy().isoformat()}&exportar=1')
    for page in (seller, admin):
        assert page.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
