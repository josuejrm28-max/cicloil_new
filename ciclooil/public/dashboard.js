/* CiclOil - Dashboard de minería de datos (usa Chart.js local en vendor/).
   Lee /api/mineria/* (tablas mineria_* de MySQL) y puede re-ejecutar el pipeline de Python. */
const COL = ['#257de0', '#f47230', '#00b894', '#f2a600'];      // categóricos (slots 1-4, validados en pares adyacentes)
const GRIS = '#c9ccd1', TINTA = '#555', AZUL = COL[0];
const colorDe = i => COL[i] || '#8a8f98';
const graficos = {};
let D = null, PRED = [], SEG = [], filtro = { estado: '', perfil: '', q: '', limite: 15 };

const f1 = n => Number(n).toLocaleString('es-EC', { maximumFractionDigits: 1 });
const f3 = n => Number(n).toLocaleString('es-EC', { maximumFractionDigits: 3 });

function dibujar(id, config) {
  if (graficos[id]) graficos[id].destroy();
  const el = document.getElementById(id);
  if (!el) return;
  config.options = Object.assign({ responsive: true, maintainAspectRatio: false, animation: { duration: 250 } }, config.options);
  graficos[id] = new Chart(el, config);
}

function baseEjes(tx, ty) {
  const tick = { color: TINTA, font: { size: 11 } };
  const t = txt => txt ? { display: true, text: txt, color: TINTA, font: { size: 11 } } : { display: false };
  return {
    x: { grid: { color: '#ececec' }, ticks: tick, title: t(tx) },
    y: { grid: { color: '#ececec' }, ticks: tick, title: t(ty), beginAtZero: true },
  };
}

async function dashboard() {
  const cont = document.getElementById('dashboard');
  if (!cont.dataset.listo) {
    cont.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
      <div><h2 style="margin:0">Dashboard de minería de datos</h2>
        <p id="d-estado" style="font-size:13px;color:#555;margin:4px 0 0"></p></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <button class="btn" id="d-rapido" title="Usa los modelos ya entrenados: recalcula perfiles y fechas con los datos nuevos (≈1 s)">Actualizar predicciones</button>
        <button class="btn g" id="d-completo" title="Vuelve a entrenar K-Means y los modelos de regresión con los datos actuales (≈20 s)">Reentrenar modelos</button>
      </div></div>
    <div id="d-msg" style="display:none;margin:10px 0;padding:9px;border-radius:5px"></div>
    <div id="d-pend"></div>
    <div id="d-cuerpo"></div>`;
    document.getElementById('d-rapido').onclick = () => ejecutarMineria('inferencia');
    document.getElementById('d-completo').onclick = () => ejecutarMineria('completo');
    cont.dataset.listo = 1;
  }
  await cargarDashboard();
}

function avisoD(texto, ok) {
  const m = document.getElementById('d-msg');
  m.textContent = texto; m.className = ok ? 'ok' : 'err'; m.style.display = 'block';
  if (ok) setTimeout(() => m.style.display = 'none', 6000);
}

async function ejecutarMineria(modo) {
  const b1 = document.getElementById('d-rapido'), b2 = document.getElementById('d-completo');
  b1.disabled = b2.disabled = true;
  const original = modo === 'completo' ? b2.textContent : b1.textContent;
  (modo === 'completo' ? b2 : b1).textContent = modo === 'completo' ? 'Entrenando… (≈20 s)' : 'Calculando…';
  try {
    const r = await api('/api/mineria/ejecutar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ modo }) });
    await cargarDashboard();
    avisoD(modo === 'completo'
      ? `Modelos reentrenados en ${r.duracion_seg} s. K-Means: k=${r.k} (silueta ${r.silueta}). Mejor regresión: ${r.mejor_modelo} (R² test ${r.test_r2}).`
      : `Predicciones actualizadas en ${r.duracion_seg} s para ${r.predicciones} vehículos.`, 1);
  } catch (e) { avisoD(e.message); }
  finally { b1.disabled = b2.disabled = false; b1.textContent = 'Actualizar predicciones'; b2.textContent = 'Reentrenar modelos'; }
}

async function cargarDashboard() {
  const [res, seg, pred] = await Promise.all([api('/api/mineria/resumen'), api('/api/mineria/segmentos'), api('/api/mineria/predicciones')]);
  D = res.ejecucion; SEG = seg; PRED = pred;
  const cuerpo = document.getElementById('d-cuerpo'), estado = document.getElementById('d-estado'), pend = document.getElementById('d-pend');
  if (!D) {
    estado.textContent = 'Todavía no se ha ejecutado el análisis.';
    pend.innerHTML = ''; cuerpo.innerHTML = `<p>Aún no hay resultados de minería. Pulsa <b>Reentrenar modelos</b> para generar los perfiles de uso y las predicciones con los datos actuales (requiere Python 3 con las librerías de <code>mineria/requirements.txt</code>).</p>`;
    return;
  }
  const fecha = String(D.ejecutado_en).replace('T', ' ').slice(0, 16);
  estado.textContent = `Último análisis: ${fecha} · modo ${D.modo} (${f1(D.duracion_seg)} s) · ${D.datos.vehiculos} vehículos y ${D.datos.cambios} cambios de aceite en la base de datos.`;
  const p = res.pendientes, nuevos = p.cambios + p.vehiculos;
  pend.innerHTML = nuevos > 0 ? `<div style="margin:10px 0;padding:9px 12px;border-radius:5px;background:#fff4d6;color:#6b4a00">
    ℹ️ Desde el último análisis se registraron <b>${p.vehiculos}</b> vehículo(s) y <b>${p.cambios}</b> cambio(s) de aceite nuevos. Pulsa <b>Actualizar predicciones</b> para incluirlos.</div>` : '';
  pintar();
}

function kpi(valor, texto, ayuda) {
  return `<div class="card" title="${esc(ayuda || '')}"><b>${valor}</b>${texto}</div>`;
}

function pintar() {
  const K = D.kmeans, R = D.regresion, E = D.etl;
  const mejor = R.modelos.find(m => m.nombre === R.mejor);
  const color = {}; K.perfiles.forEach(p => color[p.nombre] = colorDe(p.cluster));
  const cuerpo = document.getElementById('d-cuerpo');

  cuerpo.innerHTML = `
  <div class="cards" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
    ${kpi(E.vehiculos_clustering, 'vehículos segmentados', 'Vehículos con al menos 2 cambios de aceite')}
    ${kpi(K.k_optimo, 'perfiles de uso (K-Means)', 'k elegido por mayor coeficiente de silueta')}
    ${kpi(f3(K.silueta), 'coeficiente de silueta', 'De -1 a 1; sobre 0.5 indica grupos bien separados')}
    ${kpi(f3(mejor.test_r2), 'R² en datos de prueba', R.mejor)}
    ${kpi(f1(mejor.test_rmse) + ' d', 'error típico (RMSE)', 'Error cuadrático medio en días, datos de prueba')}
    ${kpi(f1(mejor.test_mae) + ' d', 'error medio absoluto (MAE)', 'Promedio del error absoluto en días')}
  </div>

  <h3>1. Perfiles de uso descubiertos (K-Means)</h3>
  <p class="nota">Cada panel resalta un perfil sobre todos los vehículos (en gris). Eje X: días promedio entre cambios; eje Y: km recorridos por día.
     Los perfiles se obtienen solo con el comportamiento real, sin usar el tipo de uso que declaró el cliente.</p>
  <div id="d-paneles" class="paneles"></div>
  <div class="dos" style="grid-template-columns:repeat(auto-fit,minmax(380px,1fr))">
    <div><h4>Perfiles</h4><div class="tw"><table>
      <tr><th>Perfil</th><th>Vehículos</th><th>Días entre cambios</th><th>Km por cambio</th><th>Km/día</th><th>Declarado (alto/medio/bajo)</th></tr>
      ${K.perfiles.map(p => `<tr><td><span class="pt" style="background:${colorDe(p.cluster)}"></span>${esc(p.nombre)}</td><td>${p.n}</td><td>${f1(p.dias_prom)}</td>
        <td>${p.km_prom}</td><td>${f1(p.km_dia)}</td><td>${p.declarado.alto} / ${p.declarado.medio} / ${p.declarado.bajo}</td></tr>`).join('')}</table></div>
      <p class="nota"><b>${K.n_inconsistentes}</b> vehículos (${f1(100 - K.pct_coincide)} %) declaran un tipo de uso distinto al de su grupo real: son candidatos a corregir en el registro.
         Concordancia con lo declarado (ARI): ${f3(K.ari_vs_declarado)}.</p></div>
    <div><h4>¿Por qué k = ${K.k_optimo}?</h4><div class="graf" style="height:210px"><canvas id="d-k"></canvas></div>
      <details><summary>Ver datos como tabla</summary><div class="tw"><table><tr><th>k</th><th>Silueta</th><th>Davies-Bouldin</th><th>Calinski-Harabasz</th><th>Inercia</th></tr>
      ${K.seleccion_k.map(s => `<tr><td>${s.k}</td><td>${s.silueta}</td><td>${s.davies_bouldin}</td><td>${s.calinski_harabasz}</td><td>${s.inercia}</td></tr>`).join('')}</table></div></details></div>
  </div>

  <h3>2. Predicción de días hasta el próximo cambio (regresión)</h3>
  <p class="nota">Variable objetivo: ${esc(R.variable_objetivo)}. ${esc(R.validacion)}. Entrenamiento: ${R.n_train} cambios de ${R.vehiculos_train} vehículos · prueba: ${R.n_test} cambios de ${R.vehiculos_test} vehículos distintos.
     El modelo ganador (<b>${esc(R.mejor)}</b>) se eligió por menor RMSE en validación cruzada, no por el resultado en la prueba.</p>
  <div class="dos">
    <div><h4>Comparación de modelos (error en días, menor es mejor)</h4><div class="graf" style="height:230px"><canvas id="d-modelos"></canvas></div>
      <div class="tw"><table><tr><th>Modelo</th><th>Mejores hiperparámetros</th><th>RMSE CV</th><th>RMSE test</th><th>MAE test</th><th>R² test</th><th>R² train</th></tr>
      ${R.modelos.map(m => `<tr ${m.nombre === R.mejor ? 'style="font-weight:600;background:#eef5ff"' : ''}><td>${esc(m.nombre)}${m.nombre === R.mejor ? ' ★' : ''}</td>
        <td style="white-space:normal;min-width:200px">${esc(Object.entries(m.mejores_params).map(([k, v]) => k + '=' + v).join(', '))}</td><td>${m.cv_rmse}</td><td>${m.test_rmse}</td><td>${m.test_mae}</td><td>${m.test_r2}</td><td>${m.train_r2}</td></tr>`).join('')}
      ${R.baselines.map(b => `<tr style="color:#666"><td>${esc(b.nombre)}</td><td>—</td><td>—</td><td>${b.test_rmse}</td><td>${b.test_mae}</td><td>${b.test_r2}</td><td>—</td></tr>`).join('')}</table></div></div>
    <div><h4>Predicho vs. real (datos de prueba)</h4><div class="graf" style="height:300px"><canvas id="d-disp"></canvas></div>
      <p class="nota">Los puntos sobre la diagonal son predicciones exactas. El modelo capta muy bien las diferencias entre perfiles; dentro de un mismo perfil queda variación aleatoria que ninguna variable explica. Error típico por perfil:
      ${R.error_por_perfil.map(e => `<b>${esc(e.perfil)}</b> ${e.rmse} d`).join(' · ')}.</p></div>
  </div>
  <h4>Variables más influyentes (importancia por permutación)</h4>
  <div class="graf" style="height:250px"><canvas id="d-imp"></canvas></div>
  <p class="nota">Cuántos días aumenta el error del modelo cuando se desordena cada variable: a mayor valor, más depende el modelo de ella.</p>

  <h3>3. Próximos cambios de aceite (predicción del modelo)</h3>
  <div id="d-kpis2" class="cards"></div>
  <div class="filtros">
    <label>Estado<select id="f-estado"><option value="">Todos</option><option>Posible abandono</option><option>Vencido</option><option>Próximo (7 días)</option><option>Al día</option></select></label>
    <label>Perfil<select id="f-perfil"><option value="">Todos</option>${K.perfiles.map(p => `<option>${esc(p.nombre)}</option>`).join('')}</select></label>
    <label>Buscar<input id="f-q" placeholder="Placa, cliente o marca"></label>
    <label>Mostrar<select id="f-lim"><option value="15">15</option><option value="50">50</option><option value="100000">Todos</option></select></label>
  </div>
  <div class="tw"><table id="d-tabla"></table></div>
  <p class="nota" id="d-nota"></p>

  <h3>4. Preparación de datos (ETL)</h3>
  <div class="dos"><div><ol style="font-size:13px;line-height:1.6;margin:0;padding-left:18px">${E.pasos.map(s => `<li>${esc(s)}</li>`).join('')}</ol></div>
    <div class="tw"><table><tr><th>Control de calidad</th><th>Resultado</th></tr>
      <tr><td>Vehículos / cambios de aceite leídos</td><td>${E.vehiculos} / ${E.cambios}</td></tr>
      <tr><td>Cambios con objetivo conocido (entrenables)</td><td>${E.eventos_modelables}</td></tr>
      <tr><td>Último cambio de cada vehículo (a predecir)</td><td>${E.eventos_sin_objetivo}</td></tr>
      <tr><td>Vehículos excluidos del clustering (menos de 2 cambios)</td><td>${E.vehiculos_excluidos_clustering}</td></tr>
      <tr><td>Nulos por variable (primer cambio, sin historial)</td><td>${Object.keys(E.nulos_por_variable).length ? Object.entries(E.nulos_por_variable).map(([k, v]) => k + ': ' + v).join('<br>') : 'ninguno'}</td></tr>
      <tr><td>Outliers por regla IQR</td><td>${Object.entries(E.outliers_iqr).map(([k, v]) => k + ': ' + v).join('<br>')}</td></tr></table></div></div>`;

  // ---------- gráficos ----------
  // paneles de dispersión (uno por perfil: pequeños múltiples, evita depender de 4 colores simultáneos)
  const xs = SEG.map(s => Number(s.dias_prom)), ys = SEG.map(s => Number(s.km_dia));
  const lim = { xmin: Math.floor(Math.min(...xs) - 3), xmax: Math.ceil(Math.max(...xs) + 3), ymax: Math.ceil(Math.max(...ys) * 1.08) };
  document.getElementById('d-paneles').innerHTML = K.perfiles.map(p => `<div class="panel"><div class="ptit"><span class="pt" style="background:${colorDe(p.cluster)}"></span>${esc(p.nombre)} <small>(${p.n})</small></div>
    <div class="graf" style="height:190px"><canvas id="d-p${p.cluster}"></canvas></div></div>`).join('');
  K.perfiles.forEach(p => {
    const pto = s => ({ x: Number(s.dias_prom), y: Number(s.km_dia), placa: s.placa, veh: s.marca + ' ' + s.modelo, decl: s.perfil_declarado });
    dibujar('d-p' + p.cluster, { type: 'scatter',
      data: { datasets: [
        { data: SEG.filter(s => s.perfil !== p.nombre).map(pto), backgroundColor: GRIS, pointRadius: 2, order: 2 },
        { data: SEG.filter(s => s.perfil === p.nombre).map(pto), backgroundColor: colorDe(p.cluster), borderColor: '#fff', borderWidth: 1.5, pointRadius: 4.5, pointHoverRadius: 7, order: 1 }] },
      options: { plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => `${c.raw.placa} · ${c.raw.veh} · ${f1(c.raw.x)} d · ${f1(c.raw.y)} km/día · declarado: ${c.raw.decl}` } } },
        scales: (() => { const e = baseEjes('días entre cambios', 'km por día'); e.x.min = lim.xmin; e.x.max = lim.xmax; e.y.max = lim.ymax; e.x.beginAtZero = false; return e; })() } });
  });

  const mejorK = K.seleccion_k.reduce((a, b) => b.silueta > a.silueta ? b : a);
  dibujar('d-k', { type: 'bar', data: { labels: K.seleccion_k.map(s => 'k=' + s.k),
      datasets: [{ data: K.seleccion_k.map(s => s.silueta), backgroundColor: K.seleccion_k.map(s => s.k === mejorK.k ? AZUL : GRIS), borderRadius: 4, maxBarThickness: 34 }] },
    options: { plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => 'Silueta: ' + c.raw } } },
      scales: (() => { const e = baseEjes('', 'coeficiente de silueta'); e.y.max = 1; return e; })() } });

  const filasM = [...R.baselines.map(b => ({ n: b.nombre.replace('Línea base: ', 'Base: '), v: b.test_rmse, base: true })),
                  ...R.modelos.map(m => ({ n: m.nombre, v: m.test_rmse, mejor: m.nombre === R.mejor }))].sort((a, b) => a.v - b.v);
  dibujar('d-modelos', { type: 'bar', data: { labels: filasM.map(f => f.n),
      datasets: [{ data: filasM.map(f => f.v), backgroundColor: filasM.map(f => f.mejor ? AZUL : f.base ? GRIS : '#8db8ee'), borderRadius: 4, maxBarThickness: 26 }] },
    options: { indexAxis: 'y', plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => 'RMSE test: ' + c.raw + ' días' } } }, scales: baseEjes('RMSE en datos de prueba (días)', '') } });

  const pts = R.dispersion, mx = Math.ceil(Math.max(...pts.map(p => Math.max(p.real, p.pred))) + 5), mn = Math.floor(Math.min(...pts.map(p => Math.min(p.real, p.pred))) - 5);
  dibujar('d-disp', { type: 'scatter', data: { datasets: [
      { data: pts.map(p => ({ x: p.real, y: p.pred })), backgroundColor: AZUL + 'aa', borderColor: '#fff', borderWidth: 1, pointRadius: 3.5, pointHoverRadius: 6, order: 1 },
      { type: 'line', data: [{ x: mn, y: mn }, { x: mx, y: mx }], borderColor: '#999', borderDash: [5, 4], borderWidth: 1.5, pointRadius: 0, order: 2 }] },
    options: { plugins: { legend: { display: false }, tooltip: { filter: c => c.datasetIndex === 0, callbacks: { label: c => `Real ${c.raw.x} d · predicho ${c.raw.y} d` } } },
      scales: (() => { const e = baseEjes('días reales hasta el siguiente cambio', 'días predichos'); e.x.min = e.y.min = mn; e.x.max = e.y.max = mx; e.x.beginAtZero = e.y.beginAtZero = false; return e; })() } });

  const imp = R.importancia.slice(0, 8);
  dibujar('d-imp', { type: 'bar', data: { labels: imp.map(i => i.variable), datasets: [{ data: imp.map(i => i.importancia), backgroundColor: AZUL, borderRadius: 4, maxBarThickness: 22 }] },
    options: { indexAxis: 'y', plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => '+' + c.raw + ' días de error' } } }, scales: baseEjes('aumento del error (días) al desordenar la variable', '') } });

  // ---------- tabla filtrable ----------
  const ids = { 'f-estado': 'estado', 'f-perfil': 'perfil', 'f-q': 'q', 'f-lim': 'limite' };
  for (const [id, k] of Object.entries(ids)) {
    const el = document.getElementById(id); el.value = filtro[k];
    el.oninput = () => { filtro[k] = k === 'limite' ? Number(el.value) : el.value; tablaPred(); };
  }
  tablaPred();
}

const ICONO = { 'Posible abandono': '✖', 'Vencido': '⚠', 'Próximo (7 días)': '⏱', 'Al día': '✔' };
const ESTILO = { 'Posible abandono': 'background:#fde3e3;color:#8a1111', 'Vencido': 'background:#fdebd0;color:#7a4300',
                 'Próximo (7 días)': 'background:#dbe9fb;color:#1d4a85', 'Al día': 'background:#e3f6e3;color:#145214' };

function tablaPred() {
  const cuenta = e => PRED.filter(p => p.estado === e).length;
  document.getElementById('d-kpis2').innerHTML =
    ['Posible abandono', 'Vencido', 'Próximo (7 días)', 'Al día'].map(e => `<div class="card" style="cursor:pointer" data-estado="${e}" title="Clic para filtrar">
      <b>${cuenta(e)}</b><span class="chip" style="${ESTILO[e]}">${ICONO[e]} ${e}</span></div>`).join('');
  document.querySelectorAll('#d-kpis2 .card').forEach(c => c.onclick = () => {
    filtro.estado = filtro.estado === c.dataset.estado ? '' : c.dataset.estado; document.getElementById('f-estado').value = filtro.estado; tablaPred(); });
  const q = filtro.q.trim().toLowerCase();
  const filas = PRED.filter(p => (!filtro.estado || p.estado === filtro.estado) && (!filtro.perfil || p.perfil === filtro.perfil) &&
    (!q || [p.placa, p.cliente, p.marca, p.modelo].join(' ').toLowerCase().includes(q)));
  document.getElementById('d-tabla').innerHTML = `<tr><th>Placa</th><th>Vehículo</th><th>Cliente</th><th>Perfil</th><th>Último cambio</th><th>Días predichos</th><th>Fecha estimada</th><th>Días restantes</th><th>Estado</th></tr>` +
    filas.slice(0, filtro.limite).map(p => `<tr><td>${esc(p.placa)}</td><td>${esc(p.marca)} ${esc(p.modelo)}</td><td>${esc(p.cliente)}</td><td title="${esc(p.perfil || '')}">${esc((p.perfil || '—').split(' · ')[0])}</td>
      <td>${p.ultimo_cambio}</td><td>${f1(p.dias_predichos)}${p.n_cambios < 3 ? ' <span title="Pocos cambios registrados: predicción menos confiable">*</span>' : ''}</td><td>${p.fecha_estimada}</td>
      <td class="${p.dias_restantes < 0 ? 'venc' : ''}">${p.dias_restantes}</td><td><span class="chip" style="${ESTILO[p.estado]}">${ICONO[p.estado]} ${p.estado}</span></td></tr>`).join('') ||
    '<tr><td colspan="9">Sin resultados para el filtro actual.</td></tr>';
  document.getElementById('d-nota').innerHTML = `Mostrando ${Math.min(filas.length, filtro.limite)} de ${filas.length} vehículos. «Posible abandono» es una regla de negocio: el cambio lleva más de la mitad del intervalo previsto de retraso.
    * = menos de 3 cambios registrados (predicción menos confiable).`;
}
