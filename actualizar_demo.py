import argparse
import sqlite3
from init_db import DB_PATH, ensure_db


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Actualiza en vivo el registro PRJ-205 en codaini_operaciones.db para demostrar el Reto 02."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Devuelve PRJ-205 a estado_actual='En desarrollo' y horas_consumidas=80.",
    )
    args = parser.parse_args()

    ensure_db(DB_PATH)

    if args.reset:
        nuevo_estado = "En desarrollo"
        nuevas_horas = 80
    else:
        nuevo_estado = "Entregado"
        nuevas_horas = 135

    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE proyectos_activos
            SET estado_actual = ?, horas_consumidas = ?
            WHERE codigo = ?
            """,
            (nuevo_estado, nuevas_horas, "PRJ-205"),
        )
        conn.commit()
        fila = cursor.execute(
            """
            SELECT codigo, cliente, sector, estado_actual, horas_consumidas,
                   horas_presupuestadas, lider_asignado, fecha_entrega
            FROM proyectos_activos
            WHERE codigo = ?
            """,
            ("PRJ-205",),
        ).fetchone()
    finally:
        conn.close()

    if not fila:
        print("No se encontró el proyecto PRJ-205 en la base de datos.")
        return

    print(
        f"PRJ-205 actualizado -> cliente: {fila[1]} | estado_actual: {fila[3]} | "
        f"horas: {fila[4]}/{fila[5]} | líder: {fila[6]} | entrega: {fila[7]}"
    )


if __name__ == "__main__":
    main()
