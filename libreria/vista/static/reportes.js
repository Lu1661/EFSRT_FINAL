(() => {
  let grafico;
  function dibujar() {
  grafico?.destroy();
  grafico = undefined;
  const canvas = document.querySelector('#ventas-chart');
  if (!canvas || !window.Chart) return;
  const data = JSON.parse(document.querySelector('#ventas-datos').textContent);
  grafico = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: data.map(row => row.fecha.split('-').slice(1).reverse().join('/')),
      datasets: [{ label: 'Ventas (S/)', data: data.map(row => row.total), backgroundColor: '#1d4ed8', borderRadius: 5, maxBarThickness: 52 }],
    },
    options: {
      responsive: true, maintainAspectRatio: false, animation: false,
      scales: { y: { beginAtZero: true, ticks: { callback: value => 'S/ ' + value } } },
      plugins: { legend: { display: false } },
    },
  });
  }
  document.addEventListener('live-results-updated', event => { if (event.detail.id === 'reportes-resultados') dibujar(); });
  dibujar();
})();
