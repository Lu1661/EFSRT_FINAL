(() => {
  function actualizarBoton(form) {
    const distinto = Number(form.elements.cantidad.value) !== Number(form.elements.stock_anterior.value)
      || Number(form.elements.stock_minimo.value) !== Number(form.elements.minimo_anterior.value);
    form.querySelector('[type=submit]').disabled = form.dataset.guardando === '1' || !distinto || !form.checkValidity();
  }
  document.addEventListener('input', event => {
    if (event.target.form?.matches('[data-stock-form]')) actualizarBoton(event.target.form);
  });
  document.addEventListener('submit', async event => {
    const form = event.target.closest('[data-stock-form]');
    if (!form) return;
    event.preventDefault();
    if (form.dataset.guardando === '1' || !form.reportValidity()) return;
    form.dataset.guardando = '1'; actualizarBoton(form);
    try {
      const minimoAntes = Number(form.elements.minimo_anterior.value);
      const minimo = Number(form.elements.stock_minimo.value);
      const prefijo = minimoAntes !== minimo ? 'Mínimo ' + minimoAntes + ' → ' + minimo + '. ' : '';
      const limite = 100 - prefijo.length;
      const motivo = await Swal.fire({ title: 'Motivo del ajuste', input: 'text', inputLabel: 'Motivo del ajuste',
        inputAttributes: { maxlength: String(limite) }, showCancelButton: true, showCloseButton: true,
        closeButtonAriaLabel: 'Cerrar mensaje', confirmButtonText: 'Guardar ajuste', cancelButtonText: 'Cancelar',
        confirmButtonColor: '#15803d', cancelButtonColor: '#475569',
        inputValidator: valor => !valor.trim() ? 'Escribe el motivo del ajuste.' :
          valor.trim().length > limite ? 'El motivo admite hasta ' + limite + ' caracteres.' : undefined,
      });
      if (!motivo.isConfirmed) return;
      const datos = Object.fromEntries(new FormData(form));
      datos.motivo = motivo.value.trim(); delete datos.csrf_token;
      const respuesta = await fetch(form.action, { method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': form.elements.csrf_token.value }, body: JSON.stringify(datos) });
      if (respuesta.status === 401) { location.assign('/login'); return; }
      const resultado = await respuesta.json();
      if (!respuesta.ok) throw new Error(resultado.error || 'No se pudo guardar el ajuste.');
      document.querySelector('#buscar-ajustes').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    } catch (error) {
      const mensaje = error instanceof SyntaxError || error instanceof TypeError ? 'No se pudo guardar. Vuelve a intentar.' : error.message;
      await Swal.fire({ icon: 'error', title: 'No se guardó el ajuste', text: mensaje, showCloseButton: true,
        closeButtonAriaLabel: 'Cerrar mensaje', confirmButtonText: 'Aceptar', confirmButtonColor: '#1d4ed8' });
    } finally {
      form.dataset.guardando = '0'; actualizarBoton(form);
    }
  });
})();
