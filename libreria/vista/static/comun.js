(() => {
  document.addEventListener('click', event => {
    const cierre = event.target.closest('[data-dismiss-message]');
    if (cierre) cierre.closest('[data-message]').hidden = true;
  });

  const menu = document.querySelector('#menu-personal');
  const botones = [...document.querySelectorAll('[data-menu]')];
  function menuAbierto(abierto) {
    menu.classList.toggle('open', abierto);
    botones.forEach(boton => boton.setAttribute('aria-expanded', String(abierto)));
  }
  if (menu) {
    botones.forEach(boton => boton.addEventListener('click', () => menuAbierto(!menu.classList.contains('open'))));
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && menu.classList.contains('open')) {
        menuAbierto(false);
        botones[0].focus();
      }
    });
    document.addEventListener('click', event => {
      if (!menu.contains(event.target) && !event.target.closest('[data-menu]')) menuAbierto(false);
    });
  }

  document.querySelector('[data-imprimir]')?.addEventListener('click', () => window.print());
  const producto = document.querySelector('[data-producto-ajuste]');
  if (producto) {
    const cantidad = document.querySelector('[data-stock-actual]');
    const mostrar = () => { cantidad.value = producto.selectedOptions[0]?.dataset.stock || '—'; };
    producto.addEventListener('change', mostrar);
    mostrar();
  }

  function normalizar(value) {
    return value.toLocaleLowerCase('es').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }
  const busquedas = new Map();
  document.querySelectorAll('form[data-live-search]').forEach(form => {
    const resultados = document.getElementById(form.dataset.liveSearch);
    const estado = form.querySelector('[data-search-status]');
    const control = { timer: undefined, solicitud: undefined, enCurso: null, renderizada: null };
    function urlBusqueda(href) {
      const url = new URL(href || form.getAttribute('action') || location.pathname, location.href);
      if (!href) url.search = new URLSearchParams(new FormData(form)).toString();
      return url;
    }
    const inicial = urlBusqueda();
    const paginaInicial = new URL(location.href).searchParams.get('pagina');
    if (paginaInicial) inicial.searchParams.set('pagina', paginaInicial);
    control.renderizada = inicial.href;
    busquedas.set(resultados.id, { form, cargar });

    async function cargar(href) {
      clearTimeout(control.timer);
      control.solicitud?.abort();
      if (!form.checkValidity()) return;
      const solicitud = new AbortController();
      control.solicitud = solicitud;
      const url = urlBusqueda(href);
      control.enCurso = url.href;
      resultados.setAttribute('aria-busy', 'true');
      if (estado) estado.textContent = 'Buscando…';
      try {
        const respuesta = await fetch(url, { signal: solicitud.signal, credentials: 'same-origin' });
        if (respuesta.redirected && new URL(respuesta.url).pathname === '/login') {
          location.assign(respuesta.url);
          return;
        }
        if (respuesta.status >= 500) throw new Error();
        const documento = new DOMParser().parseFromString(await respuesta.text(), 'text/html');
        if (solicitud.signal.aborted) return;
        const nuevos = documento.getElementById(resultados.id);
        if (!nuevos) throw new Error();
        resultados.innerHTML = nuevos.innerHTML;
        control.renderizada = url.href;
        const avisos = document.querySelector('[data-global-messages]');
        const nuevosAvisos = documento.querySelector('[data-global-messages]');
        if (avisos && nuevosAvisos) avisos.innerHTML = nuevosAvisos.innerHTML;
        const visible = new URL(location.href);
        visible.search = url.search;
        history.replaceState(null, '', visible);
        document.dispatchEvent(new CustomEvent('live-results-updated', { detail: { id: resultados.id } }));
        if (estado) estado.textContent = '';
      } catch (error) {
        if (!solicitud.signal.aborted && estado) estado.textContent = 'No se pudo filtrar. Vuelve a intentar.';
      } finally {
        if (control.solicitud === solicitud) {
          resultados.removeAttribute('aria-busy');
          control.enCurso = null;
        }
      }
    }
    function programar(event) {
      if (!event.target.name) return;
      clearTimeout(control.timer);
      const consulta = urlBusqueda().href;
      if (consulta === control.renderizada) {
        control.solicitud?.abort();
        control.enCurso = null;
        resultados.removeAttribute('aria-busy');
        if (estado) estado.textContent = '';
        return;
      }
      if (consulta === control.enCurso && !control.solicitud?.signal.aborted) return;
      control.solicitud?.abort();
      control.timer = setTimeout(() => cargar(), event.type === 'change' ? 0 : 220);
    }
    form.addEventListener('input', programar);
    form.addEventListener('change', programar);
    form.addEventListener('submit', event => { event.preventDefault(); cargar(); });
  });
  document.addEventListener('click', event => {
    const enlace = event.target.closest('[data-live-results] a[data-page]');
    if (!enlace || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    const busqueda = busquedas.get(enlace.closest('[data-live-results]').id);
    if (busqueda) { event.preventDefault(); busqueda.cargar(enlace.href); }
  });

  document.querySelectorAll('[data-product-picker]').forEach(picker => {
    const input = picker.querySelector('[data-picker-search]');
    const select = picker.querySelector('[data-picker-options]');
    const resultados = picker.querySelector('[data-picker-results]');
    const seleccionados = picker.querySelector('[data-picker-selected]');
    const cantidad = picker.closest('details').querySelector('[data-selected-count]');
    const opciones = Array.from(select.options);
    select.hidden = true;

    function ocultar() { resultados.hidden = true; input.setAttribute('aria-expanded', 'false'); }
    function dibujar() {
      seleccionados.replaceChildren();
      const elegidos = opciones.filter(opcion => opcion.selected);
      cantidad.textContent = elegidos.length + ' seleccionados';
      if (!elegidos.length) {
        const vacio = document.createElement('span');
        vacio.className = 'muted'; vacio.textContent = 'Sin productos asociados.';
        seleccionados.append(vacio);
      }
      elegidos.forEach(opcion => {
        const etiqueta = document.createElement('span');
        etiqueta.className = 'selected-product';
        const texto = document.createElement('span'); texto.textContent = opcion.textContent;
        const quitar = document.createElement('button');
        quitar.type = 'button'; quitar.textContent = '×';
        quitar.setAttribute('aria-label', 'Quitar ' + opcion.textContent);
        quitar.addEventListener('click', () => { opcion.selected = false; dibujar(); input.focus(); });
        etiqueta.append(texto, quitar); seleccionados.append(etiqueta);
      });
    }
    function buscar() {
      const filtro = normalizar(input.value.trim());
      const coincidencias = opciones.filter(opcion => !opcion.selected && normalizar(opcion.textContent).includes(filtro)).slice(0, 6);
      resultados.replaceChildren();
      coincidencias.forEach(opcion => {
        const boton = document.createElement('button');
        boton.type = 'button'; boton.className = 'search-option'; boton.textContent = opcion.textContent;
        boton.addEventListener('click', () => { opcion.selected = true; input.value = ''; dibujar(); ocultar(); input.focus(); ocultar(); });
        resultados.append(boton);
      });
      if (!coincidencias.length) {
        const texto = document.createElement('p'); texto.textContent = 'No hay más productos para esta búsqueda.';
        resultados.append(texto);
      }
      resultados.hidden = false; input.setAttribute('aria-expanded', 'true');
    }
    input.addEventListener('input', buscar);
    input.addEventListener('focus', buscar);
    input.addEventListener('keydown', event => {
      if (event.key === 'Escape') ocultar();
      if (event.key === 'ArrowDown') { event.preventDefault(); resultados.querySelector('button')?.focus(); }
      if (event.key === 'Enter') { event.preventDefault(); if (!resultados.hidden) resultados.querySelector('button')?.click(); }
    });
    document.addEventListener('click', event => { if (!picker.contains(event.target)) ocultar(); });
    select.addEventListener('change', () => { input.value = ''; dibujar(); ocultar(); });
    dibujar();
  });
})();
