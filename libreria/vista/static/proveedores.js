(() => {
  const dialogo = document.querySelector('[data-provider-dialog]');
  if (!dialogo) return;
  const form = dialogo.querySelector('[data-provider-form]');
  const aviso = form.querySelector('[data-provider-error]');
  const guardar = form.querySelector('[type=submit]');
  const cierres = [...dialogo.querySelectorAll('[data-close-provider]')];
  const busqueda = document.querySelector('#buscar-proveedores');
  let guardando = false;
  function cerrar() {
    dialogo.close();
    const url = new URL(busqueda.action);
    url.search = location.search;
    history.replaceState(null, '', url);
  }
  document.addEventListener('click', event => {
    const editar = event.target.closest('[data-proveedor-editar]');
    if (!editar) return;
    form.action = editar.dataset.url;
    form.elements.nombre.value = editar.dataset.nombre;
    form.elements.contacto.value = editar.dataset.contacto;
    const select = form.querySelector('[data-picker-options]');
    if (select) {
      const elegidos = new Set(JSON.parse(editar.dataset.productos).map(String));
      [...select.options].forEach(opcion => { opcion.selected = elegidos.has(opcion.value); });
      select.dispatchEvent(new Event('change', { bubbles: true }));
    }
    form.querySelector('details').open = false;
    aviso.hidden = true;
    dialogo.showModal();
    form.elements.nombre.focus();
  });
  cierres.forEach(boton => boton.addEventListener('click', () => { if (!guardando) cerrar(); }));
  dialogo.addEventListener('cancel', event => { event.preventDefault(); if (!guardando) cerrar(); });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (guardando || !form.reportValidity()) return;
    guardando = true; guardar.disabled = true;
    cierres.forEach(boton => { boton.disabled = true; });
    aviso.hidden = true;
    try {
      const campos = new FormData(form);
      const datos = { nombre: campos.get('nombre'), contacto: campos.get('contacto'), producto_id: campos.getAll('producto_id') };
      const respuesta = await fetch(form.action, { method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': campos.get('csrf_token') }, body: JSON.stringify(datos) });
      if (respuesta.status === 401) { location.assign('/login'); return; }
      const resultado = await respuesta.json();
      if (!respuesta.ok) throw new Error(resultado.error || 'No se pudo guardar el proveedor.');
      cerrar();
      busqueda.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    } catch (error) {
      aviso.querySelector('[data-message-text]').textContent = error instanceof SyntaxError || error instanceof TypeError
        ? 'No se pudo guardar. Vuelve a intentar.' : error.message;
      aviso.hidden = false;
    } finally {
      guardando = false; guardar.disabled = false;
      cierres.forEach(boton => { boton.disabled = false; });
    }
  });
  document.querySelector('[data-provider-auto-open]')?.click();
})();
