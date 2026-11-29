(() => {
  const dialogo = document.querySelector('[data-client-dialog]');
  if (!dialogo) return;
  const form = dialogo.querySelector('[data-client-form]');
  const aviso = form.querySelector('[data-client-error]');
  const guardar = form.querySelector('[type=submit]');
  const cierres = [...dialogo.querySelectorAll('[data-close-client]')];
  let guardando = false;

  document.addEventListener('click', event => {
    const editar = event.target.closest('[data-cliente-editar]');
    if (!editar) return;
    form.action = editar.dataset.url;
    form.elements.nombre.value = editar.dataset.clienteNombre;
    form.elements.tipo.value = editar.dataset.clienteTipo;
    form.elements.telefono.value = editar.dataset.clienteTelefono;
    aviso.hidden = true;
    dialogo.showModal();
    form.elements.nombre.focus();
  });
  cierres.forEach(boton => boton.addEventListener('click', () => { if (!guardando) dialogo.close(); }));
  dialogo.addEventListener('cancel', event => { if (guardando) event.preventDefault(); });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (guardando || !form.reportValidity()) return;
    guardando = true;
    guardar.disabled = true;
    cierres.forEach(boton => { boton.disabled = true; });
    aviso.hidden = true;
    try {
      const respuesta = await fetch(form.action, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': form.elements.csrf_token.value },
        body: JSON.stringify({ nombre: form.elements.nombre.value, tipo: form.elements.tipo.value,
          telefono: form.elements.telefono.value }),
      });
      if (respuesta.status === 401) { location.assign('/login'); return; }
      const datos = await respuesta.json();
      if (!respuesta.ok) throw new Error(datos.error || 'No se pudo guardar el cliente.');
      dialogo.close();
      document.querySelector('#buscar-clientes').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    } catch (error) {
      aviso.querySelector('[data-message-text]').textContent = error instanceof SyntaxError || error instanceof TypeError
        ? 'No se pudo guardar. Vuelve a intentar.' : error.message;
      aviso.hidden = false;
    } finally {
      guardando = false;
      guardar.disabled = false;
      cierres.forEach(boton => { boton.disabled = false; });
    }
  });
})();
