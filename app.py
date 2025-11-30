
import streamlit as st
import sqlite3
import pandas as pd

ADMIN_USER = "husarph1"
ADMIN_PASS = "SpaceGh0st"
DB = "empresa.db"

@st.cache_data
def get_connection():
    # sqlite connection - check_same_thread False for Streamlit multi-thread
    return sqlite3.connect(DB, check_same_thread=False)

def load_table(table):
    conn = get_connection()
    df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
    return df

def save_departamentos(df):
    # Ensure correct schema and types, then write to sqlite safely
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS departamentos")
    cur.execute(\"\"\"CREATE TABLE departamentos (
        ID INTEGER PRIMARY KEY,
        Nombre TEXT,
        Director TEXT,
        Email TEXT,
        Ubicacion TEXT
    )\"\"\")
    rows = df.to_records(index=False)
    cur.executemany("INSERT INTO departamentos (ID, Nombre, Director, Email, Ubicacion) VALUES (?,?,?,?,?)", rows)
    conn.commit()

def save_trabajadores(df):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS trabajadores")
    cur.execute(\"\"\"CREATE TABLE trabajadores (
        ID INTEGER PRIMARY KEY,
        Nombre TEXT,
        Correo TEXT,
        Sueldo REAL,
        ID_Departamento INTEGER
    )\"\"\")
    rows = df.to_records(index=False)
    cur.executemany("INSERT INTO trabajadores (ID, Nombre, Correo, Sueldo, ID_Departamento) VALUES (?,?,?,?,?)", rows)
    conn.commit()

st.set_page_config(layout="wide")
st.title("Empresa — Panel de administración y datos (SQLite)")

# Sidebar: login + table selector
st.sidebar.header("Control")
username = st.sidebar.text_input("Usuario")
password = st.sidebar.text_input("Contraseña", type="password")
is_admin = (username == ADMIN_USER and password == ADMIN_PASS)

table = st.sidebar.selectbox("Seleccionar tabla", ["trabajadores", "departamentos"])
search = st.sidebar.text_input("Buscar (nombre, correo, departamento, etc.)")

# Load dataframes
if table == "trabajadores":
    df = load_table("trabajadores")
    # Join to show department name for readability while keeping ID column
    conn = get_connection()
    dept = pd.read_sql_query("SELECT ID, Nombre AS Departamento FROM departamentos", conn)
    df = df.merge(dept, left_on="ID_Departamento", right_on="ID", how="left")
    # Reorder columns for display
    display_df = df[["ID", "Nombre", "ID_Departamento", "Departamento", "Correo", "Sueldo"]]
else:
    display_df = load_table("departamentos")[["ID", "Nombre", "Director", "Email", "Ubicacion"]]

# Search filter
if search:
    display_df = display_df[display_df.apply(lambda r: r.astype(str).str.contains(search, case=False).any(), axis=1)]

st.subheader(f"Tabla: {table}")
edited = st.data_editor(display_df, use_container_width=True, num_rows="dynamic")

# Admin actions
if is_admin:
    st.success("Acceso de administrador válido — puedes editar y guardar cambios.")
    if table == "departamentos":
        if st.button("Guardar cambios en Departamentos"):
            # Save ensuring schema
            save_departamentos(edited)
            st.experimental_rerun()
    else:
        if st.button("Guardar cambios en Trabajadores"):
            # When saving trabajadores, we expect the edited table to have Departamento column;
            # convert back to ID_Departamento if user edited Departamento name or ID_Departamento
            df_to_save = edited.copy()
            # If Departamento column present, try to resolve its ID
            conn = get_connection()
            dept = pd.read_sql_query("SELECT ID, Nombre FROM departamentos", conn)
            if "Departamento" in df_to_save.columns:
                # If Departamento column contains names, map to IDs; if IDs present in ID_Departamento keep them
                # Prefer ID_Departamento column if exists
                if "ID_Departamento" in df_to_save.columns:
                    pass  # assume ID_Departamento is correct
                else:
                    # Map names to IDs
                    name_to_id = dict(zip(dept["Nombre"], dept["ID"]))
                    df_to_save["ID_Departamento"] = df_to_save["Departamento"].map(name_to_id).fillna(df_to_save.get("ID_Departamento"))
            # Keep only expected cols in order: ID, Nombre, Correo, Sueldo, ID_Departamento
            cols_needed = ["ID", "Nombre", "Correo", "Sueldo", "ID_Departamento"]
            for col in cols_needed:
                if col not in df_to_save.columns:
                    df_to_save[col] = None
            df_to_save = df_to_save[cols_needed]
            save_trabajadores(df_to_save)
            st.experimental_rerun()
else:
    st.info("Inicia sesión como admin en la barra lateral para guardar cambios. (husarph1 / SpaceGh0st)")

st.markdown('---')
st.write("Agregar nuevo registro (admin solo)")
if is_admin:
    if table == "departamentos":
        st.write("**Nuevo departamento**")
        n = st.text_input("Nombre del departamento", key="new_dep_name")
        d = st.text_input("Director", key="new_dep_dir")
        e = st.text_input("Email", key="new_dep_email")
        u = st.text_input("Ubicación", key="new_dep_ubic")
        if st.button("Agregar departamento"):
            conn = get_connection()
            cur = conn.cursor()
            # Determine next ID
            cur.execute("SELECT MAX(ID) FROM departamentos")
            maxid = cur.fetchone()[0] or 0
            cur.execute("INSERT INTO departamentos (ID, Nombre, Director, Email, Ubicacion) VALUES (?,?,?,?,?)",
                        (maxid+1, n, d, e, u))
            conn.commit()
            st.success("Departamento agregado")
            st.experimental_rerun()
    else:
        st.write("**Nuevo trabajador**")
        name = st.text_input("Nombre", key="new_trab_name")
        correo = st.text_input("Correo", key="new_trab_email")
        sueldo = st.number_input("Sueldo (MXN)", min_value=0.0, key="new_trab_sueldo")
        # select department by ID with name shown
        conn = get_connection()
        depdf = pd.read_sql_query("SELECT ID, Nombre FROM departamentos", conn)
        dep_choice = st.selectbox("Departamento (ID)", options=depdf["ID"], format_func=lambda x: f\"{x} - {depdf[depdf['ID']==x]['Nombre'].values[0]}\")
        if st.button("Agregar trabajador"):
            cur = conn.cursor()
            cur.execute("SELECT MAX(ID) FROM trabajadores")
            maxid = cur.fetchone()[0] or 0
            cur.execute("INSERT INTO trabajadores (ID, Nombre, Correo, Sueldo, ID_Departamento) VALUES (?,?,?,?,?)",
                        (maxid+1, name, correo, sueldo, dep_choice))
            conn.commit()
            st.success("Trabajador agregado")
            st.experimental_rerun()
