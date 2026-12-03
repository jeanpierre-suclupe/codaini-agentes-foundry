import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "codaini_operaciones.db")

PROYECTOS_SEED = [
    ("PRJ-201", "Constructora Pacífico S.A.", "Construcción", "Entregado", 160, 160, "Carlos Mendoza", "2025-11-15"),
    ("PRJ-202", "Agroindustrias del Norte S.A.C.", "Agroindustria", "Entregado", 110, 120, "Lucía Paredes", "2026-01-20"),
    ("PRJ-203", "Clínica San Gabriel", "Salud", "Entregado", 195, 200, "Andrea Quispe", "2026-03-10"),
    ("PRJ-204", "Financiera Impulso Perú", "Finanzas", "En QA", 130, 150, "Miguel Torres", "2026-11-30"),
    ("PRJ-205", "Logística Andina S.A.C.", "Logística", "En desarrollo", 80, 140, "Jean Pierre Suclupe", "2026-12-18"),
    ("PRJ-206", "Retail Plaza Sur", "Retail", "En desarrollo", 95, 160, "Valeria Rojas", "2027-01-15"),
    ("PRJ-207", "Minera Cordillera S.A.", "Minería", "En planificación", 20, 220, "Carlos Mendoza", "2027-03-22"),
    ("PRJ-208", "Textiles Inca Export S.A.C.", "Manufactura", "Entregado", 145, 150, "Lucía Paredes", "2026-02-28"),
    ("PRJ-209", "Transportes Vía Rápida S.R.L.", "Transporte", "En QA", 112, 120, "Jean Pierre Suclupe", "2026-12-10"),
    ("PRJ-210", "EducaTech Latinoamérica", "Educación", "En desarrollo", 70, 130, "Andrea Quispe", "2027-01-28"),
    ("PRJ-211", "Laboratorios BioSalud S.A.", "Farmacéutica", "Entregado", 175, 180, "Miguel Torres", "2026-04-12"),
    ("PRJ-212", "Energía Solar del Sur S.A.C.", "Energía", "En desarrollo", 64, 150, "Valeria Rojas", "2027-02-14"),
    ("PRJ-213", "Grupo Hotelero Miramar", "Turismo", "Entregado", 90, 95, "Lucía Paredes", "2026-05-19"),
    ("PRJ-214", "Pesquera Mar Azul S.A.", "Pesca", "En pausa", 45, 140, "Carlos Mendoza", "2027-04-05"),
    ("PRJ-215", "Distribuidora Central Lima", "Distribución", "En desarrollo", 88, 125, "Jean Pierre Suclupe", "2027-01-10"),
    ("PRJ-216", "Seguros Confianza Total S.A.", "Seguros", "En QA", 152, 160, "Miguel Torres", "2026-12-22"),
    ("PRJ-217", "Inmobiliaria Horizonte Verde", "Inmobiliaria", "Entregado", 105, 110, "Andrea Quispe", "2026-06-30"),
    ("PRJ-218", "Alimentos Frescos del Valle", "Alimentos", "En desarrollo", 58, 115, "Valeria Rojas", "2027-02-02"),
    ("PRJ-219", "Telecomunicaciones Conecta S.A.", "Telecomunicaciones", "En planificación", 15, 240, "Carlos Mendoza", "2027-05-18"),
    ("PRJ-220", "Cooperativa Agraria Café Oro", "Agroindustria", "Entregado", 82, 85, "Lucía Paredes", "2026-07-25"),
    ("PRJ-221", "MetalMecánica Precisión S.A.C.", "Industria", "En desarrollo", 76, 135, "Jean Pierre Suclupe", "2027-01-30"),
    ("PRJ-222", "Comercializadora ElectroHogar", "Retail", "En QA", 118, 125, "Andrea Quispe", "2026-12-28"),
    ("PRJ-223", "Puertos y Aduanas del Callao", "Logística", "En desarrollo", 102, 190, "Miguel Torres", "2027-03-08"),
    ("PRJ-224", "Editorial Saber Digital S.A.C.", "Medios", "Entregado", 68, 70, "Valeria Rojas", "2026-08-14"),
    ("PRJ-225", "Consultora LegalLex & Asociados", "Servicios Legales", "En planificación", 12, 90, "Jean Pierre Suclupe", "2027-02-25"),
]


def ensure_db(db_path: str = DB_PATH) -> str:
    """Crea la base de datos SQLite y sus tablas si no existen, e inserta los 25 registros base."""
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS proyectos_activos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE,
                cliente TEXT,
                sector TEXT,
                estado_actual TEXT,
                horas_consumidas INTEGER,
                horas_presupuestadas INTEGER,
                lider_asignado TEXT,
                fecha_entrega TEXT
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS conversaciones (
                conversation_id TEXT PRIMARY KEY,
                agent_key TEXT,
                titulo TEXT,
                actualizado_en TEXT
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS mensajes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT,
                rol TEXT,
                contenido TEXT,
                latencia TEXT,
                creado_en TEXT
            )
            """
        )

        cursor.executemany(
            """
            INSERT OR IGNORE INTO proyectos_activos (
                codigo, cliente, sector, estado_actual,
                horas_consumidas, horas_presupuestadas,
                lider_asignado, fecha_entrega
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            PROYECTOS_SEED,
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


if __name__ == "__main__":
    path = ensure_db()
    conn = sqlite3.connect(path)
    total = conn.execute("SELECT COUNT(*) FROM proyectos_activos").fetchone()[0]
    conn.close()
    print(f"Base de datos lista en {path} ({total} proyectos activos).")
