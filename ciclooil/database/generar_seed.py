#!/usr/bin/env python3
"""
CiclOil - Generador de datos (seeder) para la base `ciclooil`.
Genera seed.sql con usuarios, vehiculos, cambios_aceite y registros_uso
con perfiles de uso realistas (alto / medio / bajo).

Uso:  python generar_seed.py        ->  crea seed.sql
Cambia SEMILLA para obtener otro conjunto de datos; con la misma semilla
siempre se genera el mismo resultado (reproducible).
"""
import random
from datetime import date, timedelta

SEMILLA = 2026
N_USUARIOS = 110
FECHA_INICIO = date(2025, 1, 1)
FECHA_FIN = date(2026, 12, 3)     # ultimo dia con datos
random.seed(SEMILLA)

NOMBRES = ["Carlos","Luis","Jorge","Juan","Pedro","Miguel","Diego","Andrés","Kevin","Bryan",
           "Joel","Washington","Wilmer","Byron","Édison","Fabricio","Marlon","Ronny","Xavier","Henry",
           "María","Ana","Rosa","Carmen","Lucía","Gabriela","Karen","Jessica","Mónica","Nancy",
           "Verónica","Priscila","Johanna","Katherine","Daniela","Yolanda","Mercedes","Patricia","Sandra","Tatiana"]
APELLIDOS = ["Cedeño","Zambrano","Mero","Loor","Vera","Intriago","Macías","Alcívar","Delgado","Párraga",
             "Moreira","Bravo","Cevallos","Pico","Chávez","Mendoza","Villamar","Briones","Solórzano","Ponce",
             "Cobeña","Giler","Palma","Quiroz","Reyes","Santana","Tuárez","Vélez","Zamora","Anchundia",
             "Rodríguez","Torres","Castro","Salazar","Álava","Mieles","Barcia","Cañarte","Muñoz","Pazmiño"]
VEHICULOS = {
    "Chevrolet": ["Sail","Aveo","Spark","D-Max","Grand Vitara"],
    "Kia": ["Rio","Picanto","Sportage","Cerato"],
    "Toyota": ["Hilux","Yaris","Corolla","Fortuner"],
    "Hyundai": ["Accent","Tucson","Elantra","Grand i10"],
    "Nissan": ["Frontier","Sentra","Versa","Kicks"],
    "Suzuki": ["Swift","Vitara","Alto","Ertiga"],
    "Mazda": ["BT-50","Mazda 3","CX-5"],
    "Great Wall": ["Wingle 5","Poer"],
}
TALLERES = ["Lubricadora El Carmen","Taller Mecánico Los Ríos","Lubricentro La Esquina",
            "Servicio Automotriz Manabí","Taller Cedeño","Lubricadora Central","Mecánica Express",
            "Auto Servicio El Rápido","Taller Zambrano","Lubricadora Vía Chone"]
OBS = ["Cambio de filtro incluido","Revisión de niveles","Se recomienda revisar frenos",
       "Cambio de filtro de aire","Sin novedades","Aceite y filtro"]
PREFIJOS_PLACA = ["MBA","MBB","MBC","MCA","MCB","MDA","MDB","MEA","GAA","PBA","ABC"]

# perfil -> (dias entre cambios (media, desv), km por mes (min, max), % de vehiculos)
PERFILES = {
    "alto":  {"dias": (32, 5),  "km_mes": (3200, 5200), "peso": 0.30},
    "medio": {"dias": (55, 8),  "km_mes": (1300, 2400), "peso": 0.40},
    "bajo":  {"dias": (82, 9),  "km_mes": (350, 900),   "peso": 0.30},
}
# ids de tipos_aceite segun schema.sql (1..6)
ACEITES_POR_PERFIL = {"alto": [1,2,3], "medio": [2,3,4], "bajo": [3,4,5,6]}

def esc(s):
    if s is None: return "NULL"
    return "'" + str(s).replace("\\","\\\\").replace("'","''") + "'"

def quitar_tildes(s):
    for a,b in zip("áéíóúñÁÉÍÓÚÑ","aeiounAEIOUN"): s = s.replace(a,b)
    return s

# ---------------- usuarios ----------------
usuarios, correos = [], set()
for i in range(1, N_USUARIOS+1):
    nom, ap1, ap2 = random.choice(NOMBRES), random.choice(APELLIDOS), random.choice(APELLIDOS)
    base = quitar_tildes(f"{nom}.{ap1}").lower().replace(" ","")
    correo = f"{base}@correo.com"
    k = 1
    while correo in correos:
        k += 1; correo = f"{base}{k}@correo.com"
    correos.add(correo)
    tel = "09" + "".join(str(random.randint(0,9)) for _ in range(8)) if random.random() > 0.08 else None
    f_reg = FECHA_INICIO - timedelta(days=random.randint(0, 120))
    usuarios.append((i, f"{nom} {ap1} {ap2}", correo, tel, f_reg))

# ---------------- vehiculos ----------------
vehiculos, placas = [], set()
vid = 0
for u in usuarios:
    n_veh = 1 if random.random() < 0.8 else 2
    for _ in range(n_veh):
        vid += 1
        perfil_real = random.choices(list(PERFILES), weights=[p["peso"] for p in PERFILES.values()])[0]
        # ~8% declara un tipo de uso distinto al real (ruido realista)
        tipo_declarado = perfil_real if random.random() > 0.08 else random.choice(list(PERFILES))
        while True:
            placa = f"{random.choice(PREFIJOS_PLACA)}-{random.randint(1000,9999)}"
            if placa not in placas: placas.add(placa); break
        marca = random.choice(list(VEHICULOS))
        modelo = random.choice(VEHICULOS[marca])
        anio = random.randint(2008, 2025)
        km_ini = random.randint(5000, 160000) if anio < 2024 else random.randint(500, 15000)
        vehiculos.append({"id": vid, "id_usuario": u[0], "placa": placa, "marca": marca,
                          "modelo": modelo, "anio": anio, "tipo_uso": tipo_declarado,
                          "perfil": perfil_real, "km_ini": km_ini})

# ---------------- simulacion de uso, cambios y lecturas ----------------
cambios, usos = [], []
for v in vehiculos:
    p = PERFILES[v["perfil"]]
    km_mes = random.randint(*p["km_mes"])
    # odometro diario
    total_dias = (FECHA_FIN - FECHA_INICIO).days + 1
    odo = {}
    acum = v["km_ini"]
    for d in range(total_dias):
        dia = FECHA_INICIO + timedelta(days=d)
        acum += max(0, int(random.gauss(km_mes/30, km_mes/30*0.35)))
        odo[dia] = acum
    v["km_actual"] = odo[FECHA_FIN]

    # cambios de aceite
    aceite_pref = random.choice(ACEITES_POR_PERFIL[v["perfil"]])
    taller_pref = random.choice(TALLERES)
    f = FECHA_INICIO + timedelta(days=random.randint(0, p["dias"][0]))
    while f <= FECHA_FIN:
        tipo = aceite_pref if random.random() < 0.85 else random.choice(ACEITES_POR_PERFIL[v["perfil"]])
        costo = round({1:18,2:22,3:28,4:32,5:42,6:48}[tipo] + random.uniform(-3, 6), 2)
        cambios.append((v["id"], tipo, f, odo[f], costo,
                        taller_pref if random.random() < 0.7 else random.choice(TALLERES),
                        random.choice(OBS) if random.random() < 0.6 else None))
        f += timedelta(days=max(15, int(random.gauss(*p["dias"]))))

    # lecturas de odometro (aprox. cada 30 dias)
    f = FECHA_INICIO + timedelta(days=random.randint(0, 25))
    previo = None
    while f <= FECHA_FIN:
        km = odo[f]
        usos.append((v["id"], f, km, 0 if previo is None else km - previo))
        previo = km
        f += timedelta(days=random.randint(26, 34))

# ---------------- escritura de seed.sql ----------------
def bloque(tabla, columnas, filas, tam=200):
    out = []
    for i in range(0, len(filas), tam):
        lote = filas[i:i+tam]
        out.append(f"INSERT INTO {tabla} ({', '.join(columnas)}) VALUES\n" +
                   ",\n".join("  (" + ", ".join(f) + ")" for f in lote) + ";\n")
    return "\n".join(out)

with open("seed.sql", "w", encoding="utf-8") as fh:
    fh.write("-- CiclOil: carga masiva inicial (generada con generar_seed.py)\n")
    fh.write("USE ciclooil;\nSET NAMES utf8mb4;\n")
    # DELETE en orden hijo -> padre (funciona con las claves foraneas activas)
    for t in ("registros_uso","cambios_aceite","vehiculos","usuarios"):
        fh.write(f"DELETE FROM {t};\n")
        fh.write(f"ALTER TABLE {t} AUTO_INCREMENT = 1;\n")
    fh.write("\n")
    fh.write(bloque("usuarios", ["id_usuario","nombre","correo","telefono","fecha_registro"],
        [[str(u[0]), esc(u[1]), esc(u[2]), esc(u[3]), esc(u[4].isoformat())] for u in usuarios]))
    fh.write("\n")
    fh.write(bloque("vehiculos", ["id_vehiculo","id_usuario","placa","marca","modelo","anio","tipo_uso","km_actual"],
        [[str(v["id"]), str(v["id_usuario"]), esc(v["placa"]), esc(v["marca"]), esc(v["modelo"]),
          str(v["anio"]), esc(v["tipo_uso"]), str(v["km_actual"])] for v in vehiculos]))
    fh.write("\n")
    fh.write(bloque("cambios_aceite", ["id_vehiculo","id_tipo_aceite","fecha_cambio","km_al_cambio","costo","taller","observaciones"],
        [[str(c[0]), str(c[1]), esc(c[2].isoformat()), str(c[3]), f"{c[4]:.2f}", esc(c[5]), esc(c[6])] for c in cambios]))
    fh.write("\n")
    fh.write(bloque("registros_uso", ["id_vehiculo","fecha_registro","km_odometro","km_recorridos"],
        [[str(r[0]), esc(r[1].isoformat()), str(r[2]), str(r[3])] for r in usos]))

print(f"usuarios={len(usuarios)} vehiculos={len(vehiculos)} cambios_aceite={len(cambios)} registros_uso={len(usos)}")
print(f"TOTAL registros cargados = {len(usuarios)+len(vehiculos)+len(cambios)+len(usos)}")
