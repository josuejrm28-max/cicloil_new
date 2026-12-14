// CiclOil - API CRUD (Express + MySQL). Ejecutar: npm install && npm start
const express = require('express');
const mysql = require('mysql2/promise');
const path = require('path');
const { spawn } = require('child_process');

const pool = mysql.createPool({
  host: process.env.DB_HOST || 'localhost',
  user: process.env.DB_USER || 'root',
  password: process.env.DB_PASS || '',
  database: process.env.DB_NAME || 'ciclooil',
  dateStrings: true,
});

// Definición de tablas y reglas de validación (se reutiliza en el frontend)
const T = {
  usuarios: { pk: 'id_usuario', label: 'nombre', campos: [
    { n: 'nombre', t: 'text', req: 1, min: 3, max: 100 },
    { n: 'correo', t: 'email', req: 1, max: 120 },
    { n: 'telefono', t: 'text', pattern: '^09\\d{8}$', ayuda: '09XXXXXXXX' } ] },
  vehiculos: { pk: 'id_vehiculo', label: 'placa', campos: [
    { n: 'id_usuario', t: 'fk', fk: 'usuarios', req: 1 },
    { n: 'placa', t: 'text', req: 1, pattern: '^[A-Z]{3}-\\d{3,4}$', ayuda: 'MBA-1234', upper: 1 },
    { n: 'marca', t: 'text', req: 1, max: 40 },
    { n: 'modelo', t: 'text', req: 1, max: 40 },
    { n: 'anio', t: 'number', req: 1, min: 1990, max: 2027 },
    { n: 'tipo_uso', t: 'enum', req: 1, op: ['alto', 'medio', 'bajo'] },
    { n: 'km_actual', t: 'number', req: 1, min: 0 } ] },
  cambios_aceite: { pk: 'id_cambio', campos: [
    { n: 'id_vehiculo', t: 'fk', fk: 'vehiculos', req: 1 },
    { n: 'id_tipo_aceite', t: 'fk', fk: 'tipos_aceite', req: 1 },
    { n: 'fecha_cambio', t: 'date', req: 1 },
    { n: 'km_al_cambio', t: 'number', req: 1, min: 1 },
    { n: 'costo', t: 'number', req: 1, min: 0, step: '0.01' },
    { n: 'taller', t: 'text', max: 80 },
    { n: 'observaciones', t: 'text', max: 255 } ] },
  registros_uso: { pk: 'id_registro', campos: [
    { n: 'id_vehiculo', t: 'fk', fk: 'vehiculos', req: 1 },
    { n: 'fecha_registro', t: 'date', req: 1 },
    { n: 'km_odometro', t: 'number', req: 1, min: 0 },
    { n: 'km_recorridos', t: 'number', min: 0, max: 65535, def: 0 } ] },
};
const LABELS = { usuarios: ['id_usuario', 'nombre'], vehiculos: ['id_vehiculo', 'placa'], tipos_aceite: ['id_tipo_aceite', 'nombre'] };

// Validación del lado del servidor: devuelve { errores, datos }
function validar(tabla, body) {
  const errores = [], datos = {};
  for (const c of T[tabla].campos) {
    let v = body[c.n];
    if (v === undefined || v === null || String(v).trim() === '') v = null;
    if (v === null) { if (c.req) errores.push(`${c.n}: es obligatorio`); datos[c.n] = c.def !== undefined ? c.def : null; continue; }
    v = String(v).trim();
    if (c.upper) v = v.toUpperCase();
    if (['number', 'fk'].includes(c.t)) {
      if (isNaN(Number(v))) { errores.push(`${c.n}: debe ser numérico`); continue; }
      v = Number(v);
      if (c.min !== undefined && v < c.min) errores.push(`${c.n}: mínimo ${c.min}`);
      if (c.max !== undefined && v > c.max) errores.push(`${c.n}: máximo ${c.max}`);
    } else {
      if (c.min && v.length < c.min) errores.push(`${c.n}: mínimo ${c.min} caracteres`);
      if (c.max && v.length > c.max) errores.push(`${c.n}: máximo ${c.max} caracteres`);
      if (c.t === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) errores.push(`${c.n}: correo no válido`);
      if (c.pattern && !new RegExp(c.pattern).test(v)) errores.push(`${c.n}: formato no válido (${c.ayuda || c.pattern})`);
      if (c.t === 'enum' && !c.op.includes(v)) errores.push(`${c.n}: valor no permitido`);
      if (c.t === 'date') {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(v) || isNaN(Date.parse(v))) errores.push(`${c.n}: fecha no válida`);
        else if (v > new Date().toISOString().slice(0, 10)) errores.push(`${c.n}: no puede ser futura`);
      }
    }
    datos[c.n] = v;
  }
  return { errores, datos };
}

function traducirError(e) {
  if (e.code === 'ER_DUP_ENTRY') return [409, 'Registro duplicado (placa, correo o fecha ya existente)'];
  if (e.code === 'ER_NO_REFERENCED_ROW_2') return [400, 'La referencia (usuario, vehículo o aceite) no existe'];
  if (e.code === 'ER_ROW_IS_REFERENCED_2') return [409, 'No se puede eliminar: tiene registros relacionados'];
  if (e.errno === 4025 || e.errno === 3819) return [400, 'Un dato incumple una restricción de la base de datos'];
  if (e.code === 'ER_BAD_NULL_ERROR') return [400, 'Falta un campo obligatorio'];
  if (e.code === 'ER_WARN_DATA_OUT_OF_RANGE') return [400, 'Valor numérico fuera del rango permitido'];
  console.error(e); return [500, 'Error interno del servidor'];
}

const app = express();
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));
app.get('/', (req, res) => res.sendFile(path.join(__dirname, 'public', 'index.html'), err => {
  if (err) res.status(500).send('Falta el archivo public/index.html dentro de la carpeta del proyecto.');
}));

app.get('/api/meta', (_, res) => res.json(T));

app.get('/api/opciones/:t', async (req, res) => {
  const l = LABELS[req.params.t];
  if (!l) return res.status(404).json({ error: 'No encontrado' });
  const [rows] = await pool.query(`SELECT ?? AS id, ?? AS texto FROM ?? ORDER BY 2`, [l[0], l[1], req.params.t]);
  res.json(rows);
});

app.get('/api/resumen', async (_, res) => {
  const q = async (sql) => (await pool.query(sql))[0];
  const [tot] = await q(`SELECT (SELECT COUNT(*) FROM usuarios) usuarios, (SELECT COUNT(*) FROM vehiculos) vehiculos,
    (SELECT COUNT(*) FROM cambios_aceite) cambios, (SELECT COUNT(*) FROM registros_uso) registros_uso`);
  const uso = await q('SELECT tipo_uso, COUNT(*) AS n FROM vehiculos GROUP BY tipo_uso');
  const base = await q(`SELECT v.id_vehiculo, v.placa, v.marca, v.modelo, v.tipo_uso, MAX(c.fecha_cambio) AS ultimo,
    ROUND(DATEDIFF(MAX(c.fecha_cambio), MIN(c.fecha_cambio)) / (COUNT(*) - 1)) AS prom_dias
    FROM vehiculos v JOIN cambios_aceite c ON c.id_vehiculo = v.id_vehiculo
    GROUP BY v.id_vehiculo HAVING COUNT(*) >= 2`);
  const hoy = new Date(new Date().toISOString().slice(0, 10));
  const proximos = base.map(b => {
    const prox = new Date(new Date(b.ultimo).getTime() + b.prom_dias * 86400000);
    return { ...b, proximo: prox.toISOString().slice(0, 10), dias_restantes: Math.round((prox - hoy) / 86400000) };
  }).sort((a, b) => a.dias_restantes - b.dias_restantes).slice(0, 10);
  res.json({ totales: tot, uso, proximos });
});

// ---------------------------------------------------------------------------
// Minería de datos: el dashboard lee los resultados que deja mineria/pipeline.py
// en las tablas mineria_* de MySQL, y puede volver a ejecutarlo.
// (Va ANTES del guard de tablas de más abajo.)
// ---------------------------------------------------------------------------
const tablaFaltante = e => e && e.code === 'ER_NO_SUCH_TABLE';

app.get('/api/mineria/resumen', async (req, res) => {
  try {
    const [[{ vehiculos }]] = await pool.query('SELECT COUNT(*) AS vehiculos FROM vehiculos');
    const [[{ cambios }]] = await pool.query('SELECT COUNT(*) AS cambios FROM cambios_aceite');
    let ejecucion = null;
    try {
      const [[fila]] = await pool.query('SELECT * FROM mineria_ejecuciones ORDER BY id_ejecucion DESC LIMIT 1');
      if (fila) { const { resultado, ...meta } = fila; ejecucion = { ...meta, ...JSON.parse(resultado) }; }
    } catch (e) { if (!tablaFaltante(e)) throw e; }
    const base = ejecucion ? ejecucion.datos : { vehiculos, cambios };
    res.json({ ejecucion, actual: { vehiculos, cambios },
      pendientes: { vehiculos: vehiculos - base.vehiculos, cambios: cambios - base.cambios } });
  } catch (e) { console.error(e); res.status(500).json({ error: 'No se pudo leer el resumen de minería' }); }
});

app.get('/api/mineria/segmentos', async (req, res) => {
  try {
    const [rows] = await pool.query(`SELECT s.id_vehiculo, v.placa, v.marca, v.modelo, s.cluster_id, s.perfil,
      s.perfil_declarado, s.coincide, s.n_cambios, s.dias_prom, s.km_prom, s.km_dia, s.pca1, s.pca2
      FROM mineria_segmentos s JOIN vehiculos v ON v.id_vehiculo = s.id_vehiculo ORDER BY s.cluster_id, v.placa`);
    res.json(rows);
  } catch (e) {
    if (tablaFaltante(e)) return res.json([]);
    console.error(e); res.status(500).json({ error: 'No se pudieron leer los segmentos' });
  }
});

app.get('/api/mineria/predicciones', async (req, res) => {
  try {
    const [rows] = await pool.query(`SELECT p.id_vehiculo, v.placa, v.marca, v.modelo, u.nombre AS cliente,
      s.perfil, p.ultimo_cambio, p.n_cambios, p.dias_predichos, p.fecha_estimada, p.modelo AS modelo_ml,
      DATEDIFF(p.fecha_estimada, CURDATE()) AS dias_restantes
      FROM mineria_predicciones p
      JOIN vehiculos v ON v.id_vehiculo = p.id_vehiculo
      JOIN usuarios u ON u.id_usuario = v.id_usuario
      LEFT JOIN mineria_segmentos s ON s.id_vehiculo = p.id_vehiculo
      ORDER BY dias_restantes, v.placa`);
    // estado: ya pasó la fecha estimada por más de la mitad del intervalo => posible abandono (regla de negocio)
    res.json(rows.map(r => ({ ...r, dias_predichos: Number(r.dias_predichos),
      estado: r.dias_restantes < -0.5 * r.dias_predichos ? 'Posible abandono'
            : r.dias_restantes < 0 ? 'Vencido' : r.dias_restantes <= 7 ? 'Próximo (7 días)' : 'Al día' })));
  } catch (e) {
    if (tablaFaltante(e)) return res.json([]);
    console.error(e); res.status(500).json({ error: 'No se pudieron leer las predicciones' });
  }
});

// Ejecuta mineria/pipeline.py (modo "completo" reentrena; "inferencia" solo recalcula con los modelos guardados)
let mineriaEnCurso = false;
function correrPipeline(modo) {
  const candidatos = process.env.PYTHON ? [process.env.PYTHON]
    : process.platform === 'win32' ? ['python', 'py', 'python3'] : ['python3', 'python'];
  const script = path.join(__dirname, 'mineria', 'pipeline.py');
  const intentar = i => new Promise((resolve, reject) => {
    const p = spawn(candidatos[i], [script, '--modo', modo], {
      cwd: __dirname, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } });
    let out = '', err = '';
    const reloj = setTimeout(() => p.kill(), 180000);
    p.stdout.on('data', d => out += d); p.stderr.on('data', d => err += d);
    p.on('error', e => { clearTimeout(reloj); reject(e); });
    p.on('close', code => { clearTimeout(reloj); resolve({ code, out, err }); });
  });
  return (async () => {
    for (let i = 0; i < candidatos.length; i++) {
      try {
        const r = await intentar(i);
        // En Windows, "python" puede ser el acceso directo de la Microsoft Store (sale sin ejecutar nada)
        if (r.code !== 0 && !r.out.trim() && !/Traceback|Error/.test(r.err) && i < candidatos.length - 1) continue;
        return r;
      } catch (e) { if (e.code !== 'ENOENT' || i === candidatos.length - 1) throw e; }
    }
  })();
}

app.post('/api/mineria/ejecutar', async (req, res) => {
  const modo = req.body && req.body.modo === 'inferencia' ? 'inferencia' : 'completo';
  if (mineriaEnCurso) return res.status(409).json({ error: 'Ya hay una ejecución en curso, espera a que termine.' });
  mineriaEnCurso = true;
  try {
    const r = await correrPipeline(modo);
    const ultima = r.out.trim().split('\n').filter(Boolean).pop() || '';
    let json = null; try { json = JSON.parse(ultima); } catch (e) { /* sin JSON */ }
    if (r.code === 0 && json && json.ok) return res.json(json);
    let msg = (json && json.error) || r.err.trim().split('\n').pop() || 'Falló la ejecución de Python';
    if (/ModuleNotFoundError|No module named/.test(r.err + msg))
      msg = 'Faltan librerías de Python. Ejecuta: pip install -r mineria/requirements.txt';
    res.status(500).json({ error: msg });
  } catch (e) {
    console.error(e);
    res.status(500).json({ error: e.code === 'ENOENT'
      ? 'No se encontró Python 3. Instálalo (python.org, marcando "Add Python to PATH") o define la variable PYTHON.'
      : 'No se pudo ejecutar el pipeline de minería' });
  } finally { mineriaEnCurso = false; }
});

app.use('/api/:t', (req, res, next) => T[req.params.t] ? next() : res.status(404).json({ error: 'Tabla no encontrada' }));

app.get('/api/:t', async (req, res) => {
  const t = req.params.t, limite = Math.min(Number(req.query.limit) || 50, 200);
  const cols = [T[t].pk, ...T[t].campos.map(c => c.n)];
  const q = String(req.query.q || '').trim();
  const where = q ? 'WHERE CONCAT_WS(\' \', ??) LIKE ?' : '';
  const pw = q ? [cols, `%${q}%`] : [];
  const [[{ total }]] = await pool.query(`SELECT COUNT(*) AS total FROM ?? ${where}`, [t, ...pw]);
  const [rows] = await pool.query(`SELECT * FROM ?? ${where} ORDER BY ?? DESC LIMIT ?`, [t, ...pw, T[t].pk, limite]);
  res.json({ total, rows });
});

app.post('/api/:t', async (req, res) => {
  const t = req.params.t, { errores, datos } = validar(t, req.body);
  if (errores.length) return res.status(400).json({ error: errores.join('; ') });
  try {
    const [r] = await pool.query('INSERT INTO ?? SET ?', [t, datos]);
    res.status(201).json({ id: r.insertId });
  } catch (e) { const [s, m] = traducirError(e); res.status(s).json({ error: m }); }
});

app.put('/api/:t/:id', async (req, res) => {
  const t = req.params.t, { errores, datos } = validar(t, req.body);
  if (errores.length) return res.status(400).json({ error: errores.join('; ') });
  try {
    const [r] = await pool.query('UPDATE ?? SET ? WHERE ?? = ?', [t, datos, T[t].pk, req.params.id]);
    if (!r.affectedRows) return res.status(404).json({ error: 'Registro no encontrado' });
    res.json({ ok: true });
  } catch (e) { const [s, m] = traducirError(e); res.status(s).json({ error: m }); }
});

app.delete('/api/:t/:id', async (req, res) => {
  const t = req.params.t;
  try {
    const [r] = await pool.query('DELETE FROM ?? WHERE ?? = ?', [t, T[t].pk, req.params.id]);
    if (!r.affectedRows) return res.status(404).json({ error: 'Registro no encontrado' });
    res.json({ ok: true });
  } catch (e) { const [s, m] = traducirError(e); res.status(s).json({ error: m }); }
});

pool.query('SELECT 1').then(() => console.log('Conexión a MySQL correcta'))
  .catch(e => console.error('No se pudo conectar a MySQL (' + e.code + '). Revisa que Wampserver esté en verde, que exista la base ciclooil y la contraseña de root.'));
app.listen(3000, () => console.log('CiclOil en http://localhost:3000'))
  .on('error', e => console.error(e.code === 'EADDRINUSE' ? 'El puerto 3000 ya está en uso: cierra la otra terminal con npm start (Ctrl + C).' : e));
