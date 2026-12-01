import json
try:
    cfg = json.load(open("config.json", encoding="utf-8"))
    bd = cfg["base_datos"]
    import mysql.connector
    conn = mysql.connector.connect(
        host=bd["host"], port=int(bd["puerto"]),
        user=bd["usuario"], password=bd["password"], database=bd["nombre_bd"])
    cur = conn.cursor()
    for t in ["entidad", "personas", "registro_conteo"]:
        cur.execute("SELECT COUNT(*) FROM " + t)
        print("MySQL", t, "filas:", cur.fetchone()[0])
    cur.execute("SELECT ID_Persona,Genero_Aproximado,Edad_Aproximada,Color_Aproximado,Corte_Cabello,Altura_Aproximada FROM personas LIMIT 12")
    print("-- personas --")
    for r in cur.fetchall():
        print("  ", r)
    cur.execute("SELECT ID_Registro,Fecha,Hora,Conteo_Hombres,Conteo_Mujeres,Conteo_Total FROM registro_conteo LIMIT 12")
    print("-- registro_conteo --")
    for r in cur.fetchall():
        print("  ", r)
    conn.close()
    print("MYSQL_OK")
except Exception as e:
    print("MySQL no disponible:", type(e).__name__)
