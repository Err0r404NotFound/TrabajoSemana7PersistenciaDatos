import os
import sys
import decimal
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox
try:
    import pyodbc
except Exception:
    pyodbc = None

CONFIG = {}


def get_connection():
    driver = CONFIG.get("driver") or os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
    server = CONFIG.get("server") or os.getenv("DB_SERVER", "")
    database = CONFIG.get("database") or os.getenv("DB_DATABASE", "")
    username = CONFIG.get("username") or os.getenv("DB_USERNAME", "")
    password = CONFIG.get("password") or os.getenv("DB_PASSWORD", "")
    trusted_env = os.getenv("DB_TRUSTED", "false").lower() == "true"
    trusted = CONFIG.get("trusted") if CONFIG.get("trusted") is not None else trusted_env
    if pyodbc is None:
        raise RuntimeError("pyodbc no está instalado")
    if trusted:
        conn_str = f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};Trusted_Connection=yes"
    else:
        conn_str = f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};UID={username};PWD={password}"
    return pyodbc.connect(conn_str)

def set_config(driver, server, database, username, password, trusted):
    CONFIG["driver"] = driver
    CONFIG["server"] = server
    CONFIG["database"] = database
    CONFIG["username"] = username
    CONFIG["password"] = password
    CONFIG["trusted"] = bool(trusted)


def row_to_dict(cursor, row):
    columns = [col[0] for col in cursor.description]
    return {columns[i]: row[i] for i in range(len(columns))}


def query_all(sql, params=None):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params or [])
        rows = cur.fetchall()
        return [row_to_dict(cur, r) for r in rows]


def query_one(sql, params=None):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params or [])
        r = cur.fetchone()
        return row_to_dict(cur, r) if r else None


def execute(sql, params=None):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params or [])
        conn.commit()


TABLES = {
    "Paises": {
        "pk": "pais_ID",
        "columns": [
            ("pais_nombre", "str", True, None),
        ],
        "children": [
            ("Ciudades", "ciudad_pais_ID"),
        ],
    },
    "Ciudades": {
        "pk": "ciudad_ID",
        "columns": [
            ("ciudad_pais_ID", "int", True, "Paises"),
            ("ciudad_nombre", "str", True, None),
        ],
        "children": [
            ("Localizaciones", "localiz_ciudad_ID"),
        ],
    },
    "Localizaciones": {
        "pk": "localiz_ID",
        "columns": [
            ("localiz_ciudad_ID", "int", True, "Ciudades"),
            ("localiz_direccion", "str", True, None),
        ],
        "children": [
            ("Departamentos", "dpto_localiz_ID"),
        ],
    },
    "Departamentos": {
        "pk": "dpto_ID",
        "columns": [
            ("dpto_nombre", "str", True, None),
            ("dpto_localiz_ID", "int", True, "Localizaciones"),
        ],
        "children": [
            ("Empleados", "empl_dpto_ID"),
            ("Historico", "emphist_dpto_ID"),
        ],
    },
    "Cargos": {
        "pk": "cargo_ID",
        "columns": [
            ("cargo_nombre", "str", True, None),
            ("cargo_sueldo_min", "decimal", False, None),
            ("cargo_sueldo_max", "decimal", False, None),
        ],
        "children": [
            ("Empleados", "empl_cargo_ID"),
            ("Historico", "emphist_cargo_ID"),
        ],
    },
    "Empleados": {
        "pk": "empl_ID",
        "columns": [
            ("empl_primer_nombre", "str", True, None),
            ("empl_primer_apellido", "str", True, None),
            ("empl_email", "str", False, None),
            ("empl_fech_nac", "date", True, None),
            ("empl_sueld", "decimal", False, None),
            ("empl_comision", "decimal", False, None),
            ("empl_cargo_ID", "int", True, "Cargos"),
            ("empl_gerente_ID", "int", False, "Empleados"),
            ("empl_dpto_ID", "int", True, "Departamentos"),
        ],
        "children": [
            ("Historico", "emphist_empl_ID"),
        ],
    },
    "Historico": {
        "pk": "emphist_ID",
        "columns": [
            ("emphist_empl_ID", "int", True, "Empleados"),
            ("emphist_cargo_ID", "int", True, "Cargos"),
            ("emphist_dpto_ID", "int", True, "Departamentos"),
        ],
        "children": [],
    },
}


def parse_value(val, typ):
    if val == "":
        return None
    if typ == "str":
        return val
    if typ == "int":
        return int(val)
    if typ == "decimal":
        return decimal.Decimal(val)
    if typ == "date":
        return datetime.strptime(val, "%Y-%m-%d").date()
    return val


def prompt_fields(table_name):
    cols = TABLES[table_name]["columns"]
    values = {}
    for name, typ, required, fk in cols:
        hint = ""
        if typ == "date":
            hint = " (YYYY-MM-DD)"
        if fk:
            hint = f" (ID de {fk})"
        while True:
            raw = input(f"{name}{hint}: ").strip()
            if raw == "" and required:
                continue
            try:
                values[name] = parse_value(raw, typ)
                break
            except Exception:
                print("Valor inválido")
    return values


def list_table(table_name):
    rows = query_all(f"SELECT * FROM {table_name}")
    for r in rows:
        print(r)


def get_by_id(table_name, id_value):
    pk = TABLES[table_name]["pk"]
    return query_one(f"SELECT * FROM {table_name} WHERE {pk} = ?", [id_value])


def create_row(table_name, values):
    cols = [c[0] for c in TABLES[table_name]["columns"]]
    placeholders = ",".join(["?"] * len(cols))
    sql = f"INSERT INTO {table_name} ({','.join(cols)}) VALUES ({placeholders})"
    params = [values.get(c) for c in cols]
    execute(sql, params)


def update_row(table_name, id_value, values):
    pk = TABLES[table_name]["pk"]
    cols = [c[0] for c in TABLES[table_name]["columns"]]
    set_clause = ",".join([f"{c} = ?" for c in cols])
    sql = f"UPDATE {table_name} SET {set_clause} WHERE {pk} = ?"
    params = [values.get(c) for c in cols] + [id_value]
    execute(sql, params)


def can_delete(table_name, id_value):
    children = TABLES[table_name]["children"]
    for child_table, fk_col in children:
        count = query_one(
            f"SELECT COUNT(*) AS cnt FROM {child_table} WHERE {fk_col} = ?",
            [id_value],
        )
        if count and (count.get("cnt") or list(count.values())[0]):
            return False
    return True


def delete_row(table_name, id_value):
    if not can_delete(table_name, id_value):
        print("No se puede borrar: existen registros relacionados")
        return
    pk = TABLES[table_name]["pk"]
    execute(f"DELETE FROM {table_name} WHERE {pk} = ?", [id_value])


def select_entity():
    names = list(TABLES.keys())
    for i, n in enumerate(names, start=1):
        print(f"{i}. {n}")
    while True:
        s = input("Seleccione entidad: ").strip()
        try:
            idx = int(s)
            if 1 <= idx <= len(names):
                return names[idx - 1]
        except Exception:
            pass


def select_operation():
    ops = ["Listar", "Ver", "Crear", "Actualizar", "Eliminar", "Salir"]
    for i, o in enumerate(ops, start=1):
        print(f"{i}. {o}")
    while True:
        s = input("Seleccione operación: ").strip()
        try:
            idx = int(s)
            if 1 <= idx <= len(ops):
                return ops[idx - 1]
        except Exception:
            pass


def run_cli():
    while True:
        entity = select_entity()
        op = select_operation()
        if op == "Salir":
            break
        if op == "Listar":
            list_table(entity)
        elif op == "Ver":
            pk = TABLES[entity]["pk"]
            s = input(f"{pk}: ").strip()
            try:
                idv = int(s)
            except Exception:
                print("ID inválido")
                continue
            r = get_by_id(entity, idv)
            print(r if r else "No encontrado")
        elif op == "Crear":
            vals = prompt_fields(entity)
            try:
                create_row(entity, vals)
                print("Creado")
            except Exception as e:
                print(f"Error: {e}")
        elif op == "Actualizar":
            pk = TABLES[entity]["pk"]
            s = input(f"{pk}: ").strip()
            try:
                idv = int(s)
            except Exception:
                print("ID inválido")
                continue
            vals = prompt_fields(entity)
            try:
                update_row(entity, idv, vals)
                print("Actualizado")
            except Exception as e:
                print(f"Error: {e}")
        elif op == "Eliminar":
            pk = TABLES[entity]["pk"]
            s = input(f"{pk}: ").strip()
            try:
                idv = int(s)
            except Exception:
                print("ID inválido")
                continue
            try:
                delete_row(entity, idv)
                print("Eliminado")
            except Exception as e:
                print(f"Error: {e}")


def main():
    try:
        run_gui()
    except Exception as e:
        messagebox.showerror("Error", str(e))
        sys.exit(1)

DISPLAY_COLUMNS = {
    "Paises": ["pais_nombre"],
    "Ciudades": ["ciudad_nombre"],
    "Localizaciones": ["localiz_direccion"],
    "Departamentos": ["dpto_nombre"],
    "Cargos": ["cargo_nombre"],
    "Empleados": ["empl_primer_nombre", "empl_primer_apellido"],
    "Historico": ["emphist_ID"],
}

def get_lookup_options(table_name):
    pk = TABLES[table_name]["pk"]
    try:
        rows = query_all(f"SELECT * FROM {table_name}")
    except Exception:
        rows = []
    opts = []
    disp = DISPLAY_COLUMNS.get(table_name, [pk])
    for r in rows:
        parts = []
        for c in disp:
            parts.append(str(r.get(c, "")))
        label = f"{r.get(pk)} - {' '.join([p for p in parts if p])}".strip()
        opts.append((r.get(pk), label))
    return opts

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("CRUD DB")
        self.entity_var = tk.StringVar()
        self.id_var = tk.StringVar()
        self.form_widgets = {}
        self.form_meta = {}
        top = ttk.Frame(root)
        top.pack(fill="x", padx=8, pady=8)
        ttk.Label(top, text="Entidad").pack(side="left")
        self.entity_cb = ttk.Combobox(top, values=list(TABLES.keys()), textvariable=self.entity_var, state="readonly")
        self.entity_cb.pack(side="left", padx=6)
        self.entity_cb.bind("<<ComboboxSelected>>", lambda e: self.on_entity_change())
        self.btn_cfg = ttk.Button(top, text="Configurar conexión", command=self.open_config)
        self.btn_cfg.pack(side="right")
        ctrl = ttk.Frame(root)
        ctrl.pack(fill="x", padx=8, pady=4)
        self.btn_list = ttk.Button(ctrl, text="Listar", command=self.on_list)
        self.btn_view = ttk.Button(ctrl, text="Ver", command=self.on_view)
        self.btn_create = ttk.Button(ctrl, text="Crear", command=self.on_create)
        self.btn_update = ttk.Button(ctrl, text="Actualizar", command=self.on_update)
        self.btn_delete = ttk.Button(ctrl, text="Eliminar", command=self.on_delete)
        self.btn_list.pack(side="left")
        self.btn_view.pack(side="left", padx=4)
        self.btn_create.pack(side="left", padx=4)
        self.btn_update.pack(side="left", padx=4)
        self.btn_delete.pack(side="left", padx=4)
        ttk.Label(ctrl, text="ID").pack(side="left", padx=10)
        self.id_entry = ttk.Entry(ctrl, textvariable=self.id_var, width=10)
        self.id_entry.pack(side="left")
        self.form_frame = ttk.LabelFrame(root, text="Formulario")
        self.form_frame.pack(fill="x", padx=8, pady=8)
        table_frame = ttk.Frame(root)
        table_frame.pack(fill="both", expand=True, padx=8, pady=8)
        self.tree = ttk.Treeview(table_frame, show="headings")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select_row)
        vs = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        vs.pack(side="right", fill="y")
        names = list(TABLES.keys())
        if names:
            self.entity_var.set(names[0])
            self.on_entity_change()

    def on_entity_change(self):
        for w in list(self.form_widgets.values()):
            w.destroy()
        self.form_widgets.clear()
        self.form_meta.clear()
        table = self.entity_var.get()
        cols = TABLES[table]["columns"]
        for i, (name, typ, required, fk) in enumerate(cols):
            lbl = ttk.Label(self.form_frame, text=name)
            lbl.grid(row=i, column=0, sticky="w", padx=4, pady=2)
            if fk:
                cb = ttk.Combobox(self.form_frame, state="readonly")
                opts = get_lookup_options(fk)
                cb["values"] = [o[1] for o in opts]
                self.form_widgets[name] = cb
                self.form_meta[name] = {"type": typ, "fk": fk, "opts": opts}
                cb.grid(row=i, column=1, sticky="we", padx=4, pady=2)
            else:
                ent = ttk.Entry(self.form_frame)
                self.form_widgets[name] = ent
                self.form_meta[name] = {"type": typ, "fk": None}
                ent.grid(row=i, column=1, sticky="we", padx=4, pady=2)
        self.form_frame.columnconfigure(1, weight=1)
        self.build_tree_columns()
        self.on_list()

    def build_tree_columns(self):
        for c in self.tree["columns"]:
            self.tree.heading(c, text="")
        self.tree["columns"] = ()
        self.tree.delete(*self.tree.get_children())
        try:
            rows = query_all(f"SELECT * FROM {self.entity_var.get()}")
        except Exception:
            rows = []
        cols = []
        if rows:
            cols = list(rows[0].keys())
        else:
            pk = TABLES[self.entity_var.get()]["pk"]
            cols = [pk] + [c[0] for c in TABLES[self.entity_var.get()]["columns"]]
        self.tree["columns"] = cols
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120, anchor="w")

    def on_list(self):
        self.tree.delete(*self.tree.get_children())
        try:
            rows = query_all(f"SELECT * FROM {self.entity_var.get()}")
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return
        for r in rows:
            vals = [r.get(c) for c in self.tree["columns"]]
            self.tree.insert("", "end", values=vals)

    def collect_values(self):
        vals = {}
        for name, meta in self.form_meta.items():
            typ = meta["type"]
            fk = meta["fk"]
            w = self.form_widgets[name]
            if fk:
                sel = w.get()
                opts = meta["opts"]
                idv = None
                for oid, label in opts:
                    if label == sel:
                        idv = oid
                        break
                vals[name] = idv
            else:
                raw = w.get().strip()
                if raw == "":
                    vals[name] = None
                else:
                    vals[name] = parse_value(raw, typ)
        return vals

    def on_create(self):
        try:
            vals = self.collect_values()
            create_row(self.entity_var.get(), vals)
            messagebox.showinfo("OK", "Creado")
            self.on_list()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def on_update(self):
        try:
            s = self.id_var.get().strip()
            idv = int(s)
        except Exception:
            messagebox.showerror("Error", "ID inválido")
            return
        try:
            vals = self.collect_values()
            update_row(self.entity_var.get(), idv, vals)
            messagebox.showinfo("OK", "Actualizado")
            self.on_list()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def on_delete(self):
        try:
            s = self.id_var.get().strip()
            idv = int(s)
        except Exception:
            messagebox.showerror("Error", "ID inválido")
            return
        try:
            delete_row(self.entity_var.get(), idv)
            messagebox.showinfo("OK", "Eliminado")
            self.on_list()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def on_view(self):
        try:
            s = self.id_var.get().strip()
            idv = int(s)
        except Exception:
            messagebox.showerror("Error", "ID inválido")
            return
        r = get_by_id(self.entity_var.get(), idv)
        if not r:
            messagebox.showinfo("Info", "No encontrado")
            return
        for name, meta in self.form_meta.items():
            fk = meta["fk"]
            w = self.form_widgets[name]
            val = r.get(name)
            if fk:
                opts = meta["opts"]
                label = None
                for oid, l in opts:
                    if oid == val:
                        label = l
                        break
                if label is not None:
                    w.set(label)
                else:
                    w.set("")
            else:
                w.delete(0, "end")
                w.insert(0, "" if val is None else str(val))
        self.fill_id_from_row(r)

    def on_select_row(self, _):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        cols = self.tree["columns"]
        r = {cols[i]: vals[i] for i in range(len(cols))}
        self.fill_id_from_row(r)
        for name, meta in self.form_meta.items():
            fk = meta["fk"]
            w = self.form_widgets[name]
            val = r.get(name)
            if fk:
                opts = meta["opts"]
                label = None
                for oid, l in opts:
                    if str(oid) == str(val):
                        label = l
                        break
                if label is not None:
                    w.set(label)
                else:
                    w.set("")
            else:
                w.delete(0, "end")
                w.insert(0, "" if val is None else str(val))

    def fill_id_from_row(self, r):
        pk = TABLES[self.entity_var.get()]["pk"]
        v = r.get(pk)
        self.id_var.set("" if v is None else str(v))

def run_gui():
    if pyodbc is None:
        raise RuntimeError("pyodbc no está instalado")
    root = tk.Tk()
    App(root)
    root.mainloop()

def open_config_window_defaults():
    d = CONFIG.get("driver") or os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
    s = CONFIG.get("server") or os.getenv("DB_SERVER", "DESKTOP-GH8BTFT\\IST")
    b = CONFIG.get("database") or os.getenv("DB_DATABASE", "RRHH")
    u = CONFIG.get("username") or os.getenv("DB_USERNAME", "")
    p = CONFIG.get("password") or os.getenv("DB_PASSWORD", "")
    t_env = os.getenv("DB_TRUSTED", "true").lower() == "true"
    t = CONFIG.get("trusted") if CONFIG.get("trusted") is not None else t_env
    return d, s, b, u, p, t

def test_connection_values(driver, server, database, username, password, trusted):
    set_config(driver, server, database, username, password, trusted)
    conn = get_connection()
    conn.close()

def make_entry(win, label, textvar, row):
    ttk.Label(win, text=label).grid(row=row, column=0, sticky="w", padx=6, pady=4)
    e = ttk.Entry(win, textvariable=textvar, width=40)
    e.grid(row=row, column=1, sticky="we", padx=6, pady=4)
    return e

def make_check(win, label, boolvar, row):
    ttk.Label(win, text=label).grid(row=row, column=0, sticky="w", padx=6, pady=4)
    c = ttk.Checkbutton(win, variable=boolvar)
    c.grid(row=row, column=1, sticky="w", padx=6, pady=4)
    return c

def val_or_empty(s):
    return s if s is not None else ""

def parse_bool_var(v):
    return bool(v.get())

def str_from_var(v):
    return v.get().strip()

def on_config_save(win, drv_v, srv_v, db_v, usr_v, pwd_v, tr_v, app):
    try:
        driver = str_from_var(drv_v)
        server = str_from_var(srv_v)
        database = str_from_var(db_v)
        username = str_from_var(usr_v)
        password = str_from_var(pwd_v)
        trusted = parse_bool_var(tr_v)
        set_config(driver, server, database, username, password, trusted)
        try:
            test_connection_values(driver, server, database, username, password, trusted)
            messagebox.showinfo("OK", "Conexión OK")
        except Exception as e:
            messagebox.showerror("Error", str(e))
        try:
            app.build_tree_columns()
            app.on_list()
        except Exception:
            pass
        win.destroy()
    except Exception as e:
        messagebox.showerror("Error", str(e))

def on_config_test(drv_v, srv_v, db_v, usr_v, pwd_v, tr_v):
    try:
        driver = str_from_var(drv_v)
        server = str_from_var(srv_v)
        database = str_from_var(db_v)
        username = str_from_var(usr_v)
        password = str_from_var(pwd_v)
        trusted = parse_bool_var(tr_v)
        test_connection_values(driver, server, database, username, password, trusted)
        messagebox.showinfo("OK", "Conexión OK")
    except Exception as e:
        messagebox.showerror("Error", str(e))

def build_config_window(app):
    win = tk.Toplevel(app.root)
    win.title("Conexión")
    drv_v = tk.StringVar()
    srv_v = tk.StringVar()
    db_v = tk.StringVar()
    usr_v = tk.StringVar()
    pwd_v = tk.StringVar()
    tr_v = tk.BooleanVar()
    d, s, b, u, p, t = open_config_window_defaults()
    drv_v.set(val_or_empty(d))
    srv_v.set(val_or_empty(s))
    db_v.set(val_or_empty(b))
    usr_v.set(val_or_empty(u))
    pwd_v.set(val_or_empty(p))
    tr_v.set(bool(t))
    make_entry(win, "Driver", drv_v, 0)
    make_entry(win, "Servidor", srv_v, 1)
    make_entry(win, "Base de datos", db_v, 2)
    make_entry(win, "Usuario", usr_v, 3)
    make_entry(win, "Contraseña", pwd_v, 4)
    make_check(win, "Trusted_Connection", tr_v, 5)
    btns = ttk.Frame(win)
    btns.grid(row=6, column=0, columnspan=2, pady=8)
    ttk.Button(btns, text="Probar", command=lambda: on_config_test(drv_v, srv_v, db_v, usr_v, pwd_v, tr_v)).pack(side="left", padx=4)
    ttk.Button(btns, text="Guardar", command=lambda: on_config_save(win, drv_v, srv_v, db_v, usr_v, pwd_v, tr_v, app)).pack(side="left", padx=4)
    win.columnconfigure(1, weight=1)
    return win

def App_open_config(self):
    build_config_window(self)

App.open_config = App_open_config

if __name__ == "__main__":
    main()
