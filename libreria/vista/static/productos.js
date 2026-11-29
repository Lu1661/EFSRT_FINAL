(() => {
  const dialogo = document.querySelector('[data-product-dialog]');
  if (!dialogo) return;
  const form = dialogo.querySelector('[data-product-form]');
  const aviso = form.querySelector('[data-product-error]');
  const guardar = form.querySelector('[type=submit]');
  const cierres = [...dialogo.querySelectorAll('[data-close-product]')];
  const busqueda = document.querySelector('#buscar-productos');
  let guardando = false;
  function cerrar() {
    dialogo.close();
    const url = new URL(busqueda.action);
    url.search = location.search;
    history.replaceState(null, '', url);
  }
  document.addEventListener('click', event => {
    const editar = event.target.closest('[data-producto-editar]');
    if (!editar) return;
    form.action = editar.dataset.url;
    for (const campo of ['codigo', 'nombre', 'categoria', 'precio']) form.elements[campo].value = editar.dataset[campo];
    form.elements.temporada_escolar.checked = editar.dataset.temporada === '1';
    aviso.hidden = true;
    dialogo.showModal();
    form.elements.codigo.focus();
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
      const datos = Object.fromEntries(new FormData(form));
      datos.temporada_escolar = form.elements.temporada_escolar.checked;
      delete datos.csrf_token;
      const respuesta = await fetch(form.action, { method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': form.elements.csrf_token.value }, body: JSON.stringify(datos) });
      if (respuesta.status === 401) { location.assign('/login'); return; }
      const resultado = await respuesta.json();
      if (!respuesta.ok) throw new Error(resultado.error || 'No se pudo guardar el producto.');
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
  document.querySelector('[data-product-auto-open]')?.click();
})();
