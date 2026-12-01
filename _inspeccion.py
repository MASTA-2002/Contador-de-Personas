import sqlite3
for archivo in ["personas.db", "personas_backup.db"]:
    print("==== " + archivo + " ====")
    try:
        c = sqlite3.connect(archivo); cur = c.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        print("Tablas:", [r[0] for r in cur.fetchall()])
        for t in ["entidad", "personas", "registro_conteo"]:
            try:
                cur.execute("SELECT COUNT(*) FROM " + t)
                print(t, "filas:", cur.fetchone()[0])
            except Exception as e:
                print(t, "->", e)
        try:
            cur.execute("SELECT * FROM personas LIMIT 8")
            for r in cur.fetchall():
                print("  persona:", r)
        except Exception as e:
            print(e)
        try:
            cur.execute("SELECT * FROM registro_conteo LIMIT 8")
            for r in cur.fetchall():
                print("  registro:", r)
        except Exception as e:
            print(e)
        c.close()
    except Exception as e:
        print("error", e)
