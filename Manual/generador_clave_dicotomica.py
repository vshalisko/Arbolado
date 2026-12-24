import argparse
import csv
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter


# ==============================================================================
# UTILIDADES DE TEXTO, DESCOMPOSICIÓN MULTI-ESTADO Y PARSEO
# ==============================================================================

def texto_limpio(elem):
    """Extrae texto plano de un nodo XML normalizando espacios."""
    if elem is None:
        return ""
    return re.sub(r"\s+", " ", "".join(elem.itertext())).strip()


def normalizar_ascii(texto):
    """Convierte a minúsculas sin acentos para comparaciones robustas."""
    if not texto:
        return ""
    nfkd = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def formatear_medida_cm(valor):
    """
    Convierte rangos entre corchetes como '[1.5-4]' en '1.5-4 cm' (sin corchetes).
    Si es 'NA' o 'DD', lo devuelve tal cual.
    """
    if not valor or valor in ("NA", "DD"):
        return valor
    limpio = valor.replace("[", "").replace("]", "").strip()
    if "cm" not in limpio.lower():
        limpio = f"{limpio} cm"
    return limpio


def formatear_conteo_sin_corchetes(valor):
    """Elimina corchetes de conteos como '[2-4] pares' -> '2-4 pares'."""
    if not valor or valor in ("NA", "DD"):
        return valor
    return valor.replace("[", "").replace("]", "").strip()


def parsear_rango_numerico(valor, multiplicar_pares=False):
    """
    Extrae (min_val, max_val) de cadenas como '[1.5-4]', '[2-4] pares', '3', etc.
    Retorna None si es 'NA', 'DD' o no contiene números.
    """
    if not valor or valor in ("NA", "DD"):
        return None
    limpio = valor.replace("[", "").replace("]", "").strip()
    nums = re.findall(r"\d+(?:[.,]\d+)?", limpio)
    if not nums:
        return None
    vals = [float(n.replace(",", ".")) for n in nums]
    vmin, vmax = min(vals), max(vals)
    if multiplicar_pares and "par" in limpio.lower():
        vmin *= 2.0
        vmax *= 2.0
    return vmin, vmax


# Expresiones fijas que contienen 'a', 'o', 'y' pero constituyen un único estado
ESTADOS_ATOMICOS_PROTEGIDOS = {
    "reducida a espinas",
    "triangular (cola de pez)",
    "pinnatífida (lóbulos oblongos)",
    "espinoso en la base",
    "entero (filamentoso)",
    "no se ramifica (monocaule)",
    "ramifica desde la base (multicaule / basal)",
    "ramifica en parte media o superior",
    "ninguna destacada",
}


# ==============================================================================
# ESQUEMAS DE SIMILITUD PARA FORMA DE HOJA, FORMA DE FOLÍOLO Y MARGEN DE HOJA
# ==============================================================================

ORDEN_SIMILITUD_FORMA = {
    # 0. Reducidas / escuamiformes / aciculares
    "reducida a espinas": 0.0,
    "escuamiforme": 0.5,
    "acicular": 1.0,
    # 1. Muy estrechas / alargadas (alta relación largo:ancho)
    "linear": 2.0,
    "oblongo-linear": 2.3,
    "linear-lanceolada": 2.6,
    "linear-oblonga": 2.9,
    "alargada": 3.0,
    "lanceolada": 3.3,
    "oblanceolada": 3.6,
    "triangular-lanceolada": 3.8,
    "oblongo-lanceolada": 4.0,
    "ovado-lanceolada": 4.2,
    "estrechamente ovada": 4.4,
    # 2. Relación largo:ancho intermedia (oblongas -> elípticas -> ovadas/obovadas)
    "oblonga": 5.0,
    "elíptico-oblonga": 5.2,
    "oblongo-elíptica": 5.4,
    "oblongo-ovada": 5.6,
    "oblongo-obovada": 5.8,
    "obovado-oblonga": 6.0,
    "ovado-oblonga": 6.2,
    "elíptica": 6.5,
    "ovado-elíptica": 6.8,
    "ovada": 7.0,
    "obovada": 7.2,
    "espatulada": 7.4,
    "rómbico-ovada": 7.6,
    "triangular": 7.8,
    "triangular (cola de pez)": 7.9,
    # 3. Anchas / redondeadas (baja relación largo:ancho)
    "anchamente ovada": 8.2,
    "cordada": 8.4,
    "suborbicular": 8.6,
    "redondeada": 8.8,
    "orbicular": 9.0,
    # 4. Formas lobuladas o profundamente partidas
    "bilobada": 10.0,
    "pandurada (lira)": 10.2,
    "lobulada": 10.4,
    "palmatilobulada": 10.6,
    "pinnatífida (lóbulos oblongos)": 10.8,
    "palmadopartida": 11.0,
}

ORDEN_SIMILITUD_MARGEN = {
    # 0. Lineales / enteros o con ondulación suave
    "entero": 1.0,
    "entero (filamentoso)": 1.2,
    "revoluto": 1.4,
    "escabroso": 1.8,
    "repando": 2.0,
    "ondulado": 2.2,
    # 1. Incisiones muy finas o redondeadas
    "crenulado": 3.0,
    "crenado": 3.3,
    "serrulado": 3.6,
    "denticulado": 3.9,
    "crenado-aserrado": 4.2,
    # 2. Incisiones intermedias (aserrados / dentados)
    "aserrado": 5.0,
    "dentado-aserrado": 5.3,
    "dentado": 5.6,
    "dentado-glanduloso": 5.9,
    "espinoso en la base": 6.2,
    "irregular": 6.5,
    # 3. Proyecciones laterales prominentes (lobados / lobulados)
    "sinuado-lobado": 7.5,
    "lobado": 8.0,
    "lobulado": 8.5,
}


def obtener_indice_similitud(campo, estado):
    """
    Devuelve la posición numérica de un estado atómico dentro de su esquema de
    similitud geométrica (forma_hoja / forma_foliolo) o de prominencia marginal
    (margen_hoja). Incluye respaldo por palabras clave para variantes nuevas.
    """
    est = estado.strip().lower()
    if campo in ("forma_hoja", "forma_foliolo"):
        if est in ORDEN_SIMILITUD_FORMA:
            return ORDEN_SIMILITUD_FORMA[est]
        norm = normalizar_ascii(est)
        if "reducid" in norm:
            return 0.0
        if "escuam" in norm:
            return 0.5
        if "acicul" in norm:
            return 1.0
        if "linear" in norm:
            return 2.5
        if "lanceol" in norm:
            return 3.5
        if "oblong" in norm:
            return 5.4
        if "elipt" in norm:
            return 6.5
        if "ovad" in norm or "obovad" in norm or "espatul" in norm:
            return 7.1
        if any(k in norm for k in ("orbicul", "redond", "cordad")):
            return 8.6
        if any(k in norm for k in ("lobul", "bilob", "pandur", "pinnatif", "partid")):
            return 10.5
        return 6.0

    if campo == "margen_hoja":
        if est in ORDEN_SIMILITUD_MARGEN:
            return ORDEN_SIMILITUD_MARGEN[est]
        norm = normalizar_ascii(est)
        if "entero" in norm or "revolut" in norm:
            return 1.2
        if "ondul" in norm or "repand" in norm:
            return 2.1
        if "cren" in norm or "serrul" in norm or "denticul" in norm:
            return 3.5
        if "aserrad" in norm:
            return 5.1
        if "dentad" in norm:
            return 5.6
        if "lob" in norm:
            return 8.0
        return 5.0

    return 0.0


def es_suculencia_incierta(valor):
    """
    Detecta valores de suculencia posible/dudosa que NO deben usarse como
    criterio diagnóstico (solo se considera la suculencia segura).
    """
    norm = normalizar_ascii(valor)
    return any(k in norm for k in ("posible", "probable", "dudos", "inciert", "?"))


def descomponer_estados(valor, modo="conjuncion"):
    """
    Descompone expresiones con conjunciones ('a', 'o', 'u', 'y', ',') o separadores
    (';') en un conjunto (frozenset) de estados atómicos simultáneos para el taxón.
    """
    if not valor:
        return frozenset({"DD"})
    val = re.sub(r"\s+", " ", valor).strip()
    if val in ("NA", "DD"):
        return frozenset({val})

    if val.lower() in ESTADOS_ATOMICOS_PROTEGIDOS:
        return frozenset({val})

    if modo == "punto_y_coma":
        partes = [p.strip() for p in val.split(";") if p.strip()]
        return frozenset(partes) if partes else frozenset({"DD"})

    if modo == "conjuncion":
        partes = re.split(r"\s*,\s*|\s+(?:a|o|u|y)\s+", val)
        limpias = [p.strip() for p in partes if p.strip()]
        return frozenset(limpias) if limpias else frozenset({val})

    return frozenset({val})


def extraer_filotaxis_xml_respaldo(ficha_elem):
    """
    Respaldo cuando <datos_adicionales>/<filotaxis> no está presente:
    extrae la filotaxis desde <etiquetas_superiores>/<tipo_hojas> o <hojas>.
    """
    etq = ficha_elem.find("etiquetas_superiores")
    dat = ficha_elem.find("datos_caracteristicas")
    fuentes = [
        texto_limpio(etq.find("tipo_hojas")) if etq is not None else "",
        texto_limpio(dat.find("hojas")) if dat is not None else "",
    ]
    for txt in fuentes:
        norm = normalizar_ascii(txt)
        if not norm:
            continue
        if "subopuest" in norm:
            return "opuestas o subopuestas"
        if "opuest" in norm:
            return "opuestas"
        if "verticilad" in norm or "verticilo" in norm:
            return "verticiladas"
        if "fasciculo" in norm:
            return "en fascículos"
        if "roseta" in norm:
            return "en rosetas"
        if "espiral" in norm or "helicoidal" in norm:
            return "en espiral"
        if "altern" in norm:
            return "alternas"
        if "distic" in norm:
            return "dísticas"
    return "DD"


def extraer_altura_max_m(ficha_elem):
    """Extrae el rango de altura (en m) desde <datos_caracteristicas>/<altura>."""
    dat = ficha_elem.find("datos_caracteristicas")
    if dat is None:
        return None
    txt = texto_limpio(dat.find("altura"))
    if not txt:
        return None
    nums = re.findall(r"\d+(?:[.,]\d+)?", txt)
    vals = [float(n.replace(",", ".")) for n in nums if 0 < float(n.replace(",", ".")) <= 100]
    if not vals:
        return None
    return min(vals), max(vals)


# ==============================================================================
# CONSTRUCCIÓN DE LA MATRIZ DE DATOS DESDE FICHAS_XML
# ==============================================================================

CAMPOS_DA = [
    "supergrupo", "ruderal", "medicinal", "tipo_hoja", "subtipo_hoja",
    "persistencia_hoja", "forma_hoja", "forma_foliolo", "peciolo", "margen_hoja",
    "foliolos_prim_numero", "largo_hoja", "largo_foliolo", "sistema_sexual",
    "inflorescencia", "simetria_floral", "perianto", "sexualidad_floral",
    "fruto", "largo_estrobilos_fem", "espinas", "latex",
    "ramificacion_tallo", "filotaxis", "roseta_apical", "suculencia",
    "textura_enves", "base_hoja", "apice_hoja", "largo_peciolo",
    "espinas_pareadas", "espinas_solitarias", "raices_adventicias",
    "madera_tallo", "particularidades_vegetativas",
]

CAMPOS_MULTIESTADO_CONJ = {
    "subtipo_hoja", "forma_hoja", "forma_foliolo",
    "base_hoja", "apice_hoja", "margen_hoja",
}
CAMPOS_MULTIESTADO_PYC = {"particularidades_vegetativas"}

CAMPOS_SIMILITUD_ORDENADA = {"forma_hoja", "forma_foliolo", "margen_hoja"}

CAMPOS_EXCLUIR_NA = {
    "forma_hoja", "forma_foliolo", "margen_hoja",
    "textura_enves", "base_hoja", "apice_hoja",
    "largo_peciolo", "espinas_pareadas", "espinas_solitarias",
}


def construir_matriz_desde_xml(xml_path):
    """
    Lee el archivo Fichas_XML y construye la matriz de datos (lista de dicts).
    """
    tree = ET.parse(xml_path)
    root = tree.getroot()
    fichas = root.findall("ficha")

    matriz = []
    for ficha in fichas:
        tax = ficha.find("taxonomia")
        nom_cient = texto_limpio(tax.find("nombre_cientifico")) if tax is not None else ""
        nom_comun = texto_limpio(tax.find("nombre_comun")) if tax is not None else ""
        if not nom_cient:
            continue

        fila = {
            "nombre_cientifico": nom_cient,
            "nombre_comun": nom_comun,
            "altura_rango_m": extraer_altura_max_m(ficha),
        }

        da = ficha.find("datos_adicionales")
        for campo in CAMPOS_DA:
            val = texto_limpio(da.find(campo)) if da is not None else "DD"
            fila[campo] = val if val else "DD"

        if fila["filotaxis"] == "DD":
            fila["filotaxis"] = extraer_filotaxis_xml_respaldo(ficha)

        part_norm = normalizar_ascii(fila["particularidades_vegetativas"])
        ## Nota: los valores en part_norm ya pasaron por la normalización ascii,
        ## por lo cual no debe llevar letras con accento
        if part_norm == "na":
            fila["particularidades_vegetativas"] = "DD"

        if fila["tipo_hoja"] == "compuesta":
            fila["apice_hoja"] = "NA"
            fila["base_hoja"] = "NA"

        if es_suculencia_incierta(fila["suculencia"]):
            fila["suculencia_segura"] = "DD"
        else:
            fila["suculencia_segura"] = fila["suculencia"]

        if fila["ramificacion_tallo"] == "no se ramifica (monocaule)":
            fila["tallo_monocaule"] = "si"
        else:
            fila["tallo_monocaule"] = "no"

        if "yemas apicales conicas" in part_norm or "yema apical conica" in part_norm:
            fila["yemas_conicas"] = "si"
            if ("estipulas envolventes largas (exceden 30 mm)" in part_norm
                or "(estipulas terminales) largas (exceden 30 mm)" in part_norm):
              fila["yemas_conicas_largas"] = "si"
            else:
              fila["yemas_conicas_largas"] = "no"
        else:
            fila["yemas_conicas"] = "no"
            fila["yemas_conicas_largas"] = "NA"

        if ("aguijones conicos densos en el tronco" in part_norm 
              or "aguijones conicos en tronco" in part_norm):
            fila["aguijones_conicos_tronco"] = "si"
        else:
            fila["aguijones_conicos_tronco"] = "no"

        if "glandulas oleiferas translucidas" in part_norm:
            fila["glandulas_oliferas"] = "si"
        else:
            fila["glandulas_oliferas"] = "no"

        if "culmos huecos" in part_norm:
            fila["culmos_huecos"] = "si"
        else:
            fila["culmos_huecos"] = "no"

        if "tricomas urticantes" in part_norm:
            fila["tricomas_urticantes"] = "si"
        else:
            fila["tricomas_urticantes"] = "no"

        if (
            "tallos con costillas" in part_norm
            or "tallos columnares acostillados" in part_norm
            or "tallos triangulares acostillados" in part_norm
        ):
            fila["costillas_tallo"] = "si"
        else:
            fila["costillas_tallo"] = "no"

        if fila["peciolo"] in ("DD", "NA"):
            fila["peciolo_alado"] = "NA"
        else:
            if (
                "peciolo alado" in part_norm
                or "peciolo anchamente alado" in part_norm
            ):
                fila["peciolo_alado"] = "si"
            else:
                fila["peciolo_alado"] = "no"

        if (
            "corteza exfoliante" in part_norm
            or "corteza papiracea exfoliante" in part_norm
            or "corteza lisa exfoliante" in part_norm
        ):
            fila["corteza_exfoliante"] = "si"
        else:
            fila["corteza_exfoliante"] = "no"

        if (
            "corteza con vetas verdes fotosintéticas" in part_norm
            or "corteza de árboles jóvenes es verde" in part_norm
            or "corteza joven verdosa" in part_norm
            or "ramillas cilíndricas verdes fotosinteticas" in part_norm
            or "tallos columnares acostillados fotosinteticos" in part_norm
            or "tallos triangulares acostillados fotosinteticos" in part_norm
            or "tallos columnares acostillados fotosinteticos" in part_norm
            or "tallos articulados en cladodios fotosinteticos" in part_norm
        ):
            fila["corteza_fotosintetica"] = "si"
        else:
            fila["corteza_fotosintetica"] = "no"


        sub_norm = normalizar_ascii(fila["subtipo_hoja"])
        r_largo = parsear_rango_numerico(fila["largo_hoja"], multiplicar_pares=False)
        if "reducid" in sub_norm or "rudiment" in sub_norm:
            fila["hojas_diminutas"] = "si"
        elif fila["largo_hoja"] == "DD":
            fila["hojas_diminutas"] = "DD"
        elif r_largo is not None and r_largo[1] < 2.5:
            fila["hojas_diminutas"] = "si"
        else:
            fila["hojas_diminutas"] = "no"

        if fila["largo_hoja"] == "DD":
            fila["hojas_gigantes"] = "DD"
        elif r_largo is not None and r_largo[1] > 50.0:
            fila["hojas_gigantes"] = "si"
        else:
            fila["hojas_gigantes"] = "no"

        f_largo = parsear_rango_numerico(fila["largo_foliolo"], multiplicar_pares=False)
        if fila["largo_foliolo"] in ("DD", "NA"):
            fila["foliolos_diminutos"] = "DD"
        elif f_largo is not None and f_largo[1] < 1:
            fila["foliolos_diminutos"] = "si"
        else:
            fila["foliolos_diminutos"] = "no"

        if fila["tipo_hoja"] == "compuesta":
            fila["lamina_ancha"] = "NA"
        elif fila["forma_hoja"] in ("DD", "NA"):
            fila["lamina_ancha"] = "DD"
        elif fila["forma_hoja"] in (
            "bilobada",
            "palmatilobulada",
            "anchamente ovada a cordada",
            "orbicular a anchamente ovada",
            "suborbicular a ovada",
        ):
            fila["lamina_ancha"] = "si"
        else:
            fila["lamina_ancha"] = "no"

        if fila["forma_hoja"] in ("DD", "NA"):
            fila["hoja_lobulada"] = "DD"
        elif fila["forma_hoja"] in ("palmatilobulada", "lobulada", "bilobada"):
            fila["hoja_lobulada"] = "si"
        else:
            fila["hoja_lobulada"] = "no"
            
        if fila["fruto"] in ("DD", "NA"):
            fila["fruto_carnoso"] = "NA"
        elif fila["fruto"] in (
                  "baya", "bellota", "drupa", 
                  "fruto agregado carnoso", "hesperidio",
                  "polidrupa agregada", "pomo", 
                  "aquenios o drupeolas en sicono"
                  ):
            fila["fruto_carnoso"] = "si"
        else:
            fila["fruto_carnoso"] = "no"

        for campo in CAMPOS_MULTIESTADO_CONJ:
            fila[f"{campo}_estados"] = descomponer_estados(fila[campo], modo="conjuncion")
        for campo in CAMPOS_MULTIESTADO_PYC:
            fila[f"{campo}_estados"] = descomponer_estados(
                fila["particularidades_vegetativas"], modo="punto_y_coma"
            )

        if nom_comun:
            fila["etiqueta_especie"] = f"*{nom_cient}* [{nom_comun}]"
        else:
            fila["etiqueta_especie"] = f"*{nom_cient}*"

        matriz.append(fila)

    return matriz


def exportar_matriz_csv(matriz, ruta_csv):
    """
    Exporta la matriz de datos construida a un archivo CSV UTF-8 con BOM.
    """
    columnas_base = [
        "nombre_cientifico", "nombre_comun",
        "tipo_hoja", "subtipo_hoja", "ramificacion_tallo", "tallo_monocaule",
        "suculencia", "filotaxis", "roseta_apical", "costillas_tallo",
        "forma_hoja", "forma_foliolo", "margen_hoja", "persistencia_hoja", 
        "peciolo", "peciolo_alado", "espinas", "espinas_pareadas", "espinas_solitarias", 
        "hoja_lobulada", "lamina_ancha",
        "yemas_conicas", "yemas_conicas_largas", "latex", "corteza_exfoliante", 
        "corteza_fotosintetica", "culmos_huecos",
        "glandulas_oliferas", "hojas_diminutas", "hojas_gigantes",
        "foliolos_diminutos", "particularidades_vegetativas",
        "textura_enves", "base_hoja", "apice_hoja", "largo_peciolo",
        "raices_adventicias", "madera_tallo", "aguijones_conicos_tronco",
        "foliolos_prim_numero", "largo_hoja", "largo_foliolo", "tricomas_urticantes",
        "largo_estrobilos_fem", "fruto_carnoso", "fruto", "inflorescencia",
        "simetria_floral", "perianto", "sexualidad_floral", "sistema_sexual",
        "altura_m", "supergrupo",
    ]

    estados_cols = []
    for campo in ("subtipo_hoja", "forma_hoja", "forma_foliolo", "margen_hoja", "base_hoja", "apice_hoja"):
        universo = sorted({
            e for row in matriz for e in row[f"{campo}_estados"]
            if e not in ("NA", "DD")
        })
        if campo in CAMPOS_SIMILITUD_ORDENADA:
            universo.sort(key=lambda e: (obtener_indice_similitud(campo, e), e))
        for e in universo:
            estados_cols.append((campo, e, f"{campo}:{e}"))

    columnas = columnas_base + [c[2] for c in estados_cols]

    with open(ruta_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columnas)
        writer.writeheader()
        for row in matriz:
            alt = row["altura_rango_m"]
            alt_str = (
                f"{alt[0]:g}-{alt[1]:g}" if alt and alt[0] != alt[1]
                else (f"{alt[0]:g}" if alt else "DD")
            )
            out = {c: row.get(c, "DD") for c in columnas_base if c != "altura_m"}
            out["altura_m"] = alt_str
            for campo, estado, col_name in estados_cols:
                est_set = row[f"{campo}_estados"]
                if "DD" in est_set:
                    out[col_name] = "DD"
                elif "NA" in est_set:
                    out[col_name] = "NA"
                else:
                    out[col_name] = "1" if estado in est_set else "0"
            writer.writerow(out)


# ==============================================================================
# DEFINICIÓN DE CARACTERES EN EL ORDEN CONFIGURADO DE LA CLAVE BASE
# ==============================================================================

CRITERIOS_PRIORIDAD = [
    (2, "cat", "suculencia_segura", "Suculencia"),
    (2, "cat", "tallo_monocaule", "Planta monocaule"),
    (3, "cat", "espinas", "Presencia de espinas"),
    (3, "cat", "espinas_pareadas", "Espinas pareadas en el tallo"),
    (3, "cat", "espinas_solitarias", "Espinas o aguijones solitarios en el tallo"),
    (4, "cat", "aguijones_conicos_tronco", "Presencia de aguijones conicos en tronco"),
    (4, "cat", "roseta_apical", "Presencia de roseta apical"),
    (4, "cat", "culmos_huecos", "Culmos huecos leñosos con nudos prominentes"),
    (4, "cat", "hoja_lobulada", "Hojas simples lobuladas o bilobadas"),
    (4, "cat", "hojas_diminutas", "Hojas diminutas (< 2.5 cm o reducidas)"),
    (4, "cat", "hojas_gigantes", "Hojas gigantes (> 50 cm)"),
    (4, "cat", "lamina_ancha", "Hojas simples con lamina ancha"),
    (5, "cat", "filotaxis", "Filotaxis (disposición foliar)"),
    (5, "cat", "costillas_tallo", "Presencia de costillas"),
    (5, "cat", "corteza_exfoliante", "Corteza exfoliante"),
    (5, "cat", "corteza_fotosintetica", "Tallo fotosintético"),
    (6, "multi", "subtipo_hoja", "Morfología foliar"),
    (6, "cat", "peciolo", "Presencia de pecíolo"),
    (7, "cat", "foliolos_diminutos", "Folíolos diminutos (< 1 cm)"),
    (7, "num_fol", "foliolos_prim_numero", "Número de folíolos de primer orden"),
    (8, "cat", "yemas_conicas", "Presencia de yemas apicales cónicas"),
    (8, "cat", "raices_adventicias", "Presencia de raices adventicias aereas"),
    (9, "cat", "glandulas_oliferas", "Glandulas oliferas"),
    (9, "cat", "peciolo_alado", "Pecíolo marcadamente alado"),
    (9, "multi", "margen_hoja", "Margen de la hoja o folíolo"),
    (9, "num_cm", "largo_hoja", "Largo de la hoja"),
    (14, "cat", "latex", "Presencia de látex"),
    (14, "cat", "tricomas_urticantes", "Presencia de tricomas urticantes"),
    (10, "cat", "textura_enves", "Textura del envés foliar"),
    (10, "cat", "yemas_conicas_largas", "Yemas conicas largas (> 3 cm)"),
    (12, "num_cm", "largo_peciolo", "Largo del pecíolo"),
    (11, "multi", "apice_hoja", "Ápice de la hoja o folíolo"),
    (11, "multi", "base_hoja", "Base de la hoja o folíolo"),
    (10, "multi", "forma_hoja", "Forma de la hoja"),
    (10, "multi", "forma_foliolo", "Forma del folíolo"),
    (12, "num_cm", "largo_foliolo", "Largo del folíolo"),
    (13, "cat", "madera_tallo", "Lignificación del tallo"),
    (15, "num_cm", "largo_estrobilos_fem", "Largo de conos de semillas"),
    (15, "cat", "fruto_carnoso", "Fruto carnoso"),
    (15, "cat", "fruto", "Tipo de fruto"),
    (15, "cat", "inflorescencia", "Tipo de inflorescencia"),
    (15, "cat", "simetria_floral", "Simetría floral"),
    (15, "cat", "perianto", "Desarrollo del perianto"),
    (15, "cat", "sexualidad_floral", "Sexualidad floral"),
    (15, "cat", "sistema_sexual", "Sistema sexual de la planta"),
    (16, "cat", "ramificacion_tallo", "Patrón de ramificación del tallo"),
    (16, "cat", "persistencia_hoja", "Persistencia del follaje"),
    (16, "num_m", "altura_rango_m", "Altura máxima de la planta"),
]


def _pluralizar_descriptor_hoja(estado):
    if estado == "reducida a espinas":
        return "reducidas a espinas"
    conectores = {"a", "o", "u", "y", "de", "en", "sin", "con"}
    res = []
    for p in estado.split():
        pl = p.lower()
        if pl in conectores:
            res.append(p)
        elif pl.endswith(("a", "e")):
            res.append(p + "s")
        elif pl.endswith(("l", "r")):
            res.append(p + "es")
        else:
            res.append(p)
    return " ".join(res)


def _unir_es(lista):
    if not lista:
        return ""
    if len(lista) == 1:
        return lista[0]
    conj = "u" if lista[-1].lower().startswith(("o", "ó", "ho")) else "o"
    return ", ".join(lista[:-1]) + f" {conj} {lista[-1]}"


def _describir_estado_cat(campo, estado):
    if campo == "tallo_monocaule":
        return "Tallo no ramificado (monocaule)" if estado == "si" else "Tallo ramificado o planta con varios tallos"
    if campo == "ramificacion_tallo":
        if estado == "no se ramifica (monocaule)":
            return "Tallo no ramificado (monocaule)"
        if estado == "ramifica desde la base (multicaule / basal)":
            return "Tallo ramificado desde la base (multicaule / basal)"
        return "Tallo ramificado en la parte media o superior"
    if campo in ("suculencia", "suculencia_segura"):
        if estado == "no":
            return "Sin suculencia en tallos ni hojas"
        return f"Con suculencia ({estado})"
    if campo == "filotaxis":
        if estado == "NA":
            return "Sin hojas aparentes"
        return f"Hojas {estado}"
    if campo == "roseta_apical":
        return "Con roseta de hojas en la parte superior del tallo" if estado == "si" else "Sin roseta apical"
    if campo == "hoja_lobulada":
        return "Hojas lobuladas o bilobadas" if estado == "si" else "Hojas no lobuladas ni bilobadas"
    if campo == "lamina_ancha":
        if estado == "si":
            return "Lamina foliar con largo igual o menor al ancho (orbicular, suborbicular, circular, anchamente ovada)"
        else:
            return "Lamina foliar mas larga que ancha, no es orbicular, suborbicular, circular, ni anchamente ovada"
    if campo == "costillas_tallo":
        return "Tallo con costillas" if estado == "si" else "Tallo sin costillas"
    if campo == "corteza_fotosintetica":
        return "Corteza externa o tallo maduro verdes (al menos por parte)" if estado == "si" else "Corteza externa o tallo maduro no son verdes"      
    if campo == "raices_adventicias":
        return "Planta con raíces adventicias aereas" if estado == "si" else "Planta sin raíces adventicias aereas"
    if campo == "madera_tallo":
        return "Tallo lignificado" if estado == "si" else "Tallo sin lignificación verdadera (tallo fibroso o suculento)"
    if campo == "culmos_huecos":
        return "Presenta culmos huecos leñosos con nudos prominentes" if estado == "si" else "No presenta culmos huecos leñosos con nudos prominentes"
    if campo == "corteza_exfoliante":
        return "Corteza exfoliante" if estado == "si" else "Corteza no exfoliante"
    if campo == "glandulas_oliferas":
        return "Glandulas oliferas translucidas sobre las hojas" if estado == "si" else "Sin glandulas oliferas translucidas sobre las hojas"
    if campo == "aguijones_conicos_tronco":
        return "Tronco con aguijones conicos" if estado == "si" else "Sin aguijones conicos en tronco"
    if campo == "tricomas_urticantes":
        return "Planta con tricomas urticantes" if estado == "si" else "Planta sin tricomas urticantes"
    if campo == "hojas_gigantes":
        return "Hojas muy grandes (> 50 cm de largo)" if estado == "si" else "Hojas no muy grandes (≤ 50 cm de largo)"
    if campo == "hojas_diminutas":
        return "Hojas diminutas (< 2.5 cm o reducidas)" if estado == "si" else "Hojas no diminutas ni reducidas (≥ 2.5 cm de largo)"
    if campo == "subtipo_hoja":
        if estado == "NA":
            return "Hojas simples con lámina ordinaria"
        return f"Hojas {_pluralizar_descriptor_hoja(estado)}"
    if campo == "foliolos_diminutos":
        if estado == "si":
            return "Foliolos diminutos (< 1 cm)"
        if estado == "no":
            return "Foliolos más largos que 1 cm"
        return "Hojas sin foliolos"
    if campo == "peciolo":
        if estado == "si":
            return "Hojas con pecíolo presente"
        if estado == "no":
            return "Hojas sésiles (sin pecíolo)"
        return "Pecíolo no aplicable"
    if campo == "peciolo_alado":
        if estado == "si":
            return "Pecíolo marcadamente alado"
        if estado == "no":
            return "Pecíolo sin alas o con ala muy estrecha"
        return "Pecíolo no aplicable"
    if campo == "forma_hoja":
        return f"Forma foliar {estado}"
    if campo == "forma_foliolo":
        return f"Forma del folíolo {estado}"
    if campo == "textura_enves":
        return f"Envés foliar {estado}"
    if campo == "base_hoja":
        return f"Base foliar {estado}"
    if campo == "apice_hoja":
        return f"Ápice foliar {estado}"
    if campo == "margen_hoja":
        return f"Margen foliar {estado}"
    if campo == "persistencia_hoja":
        mapa_pers = {"caduca": "caduco", "parcialmente caduca": "parcialmente caduco", "perenne": "perenne"}
        return f"Follaje {mapa_pers.get(estado, estado)}" if estado != "NA" else "Sin hojas aparentes"
    if campo == "espinas":
        return "Planta con espinas o aguijones presentes en tallo o peciolo" if estado == "si" else "Planta sin espinas (inerme)"
    if campo == "espinas_pareadas":
        return "Espinas pareadas presentes en el tallo" if estado == "si" else "Sin espinas pareadas en el tallo"
    if campo == "espinas_solitarias":
        return "Espinas o aguijones solitarios presentes en el tallo" if estado == "si" else "Sin espinas ni aguijones solitarios en el tallo"
    if campo == "yemas_conicas":
        return "Con yemas apicales cónicas (estípulas terminales)" if estado == "si" else "Sin yemas apicales cónicas"
    if campo == "yemas_conicas_largas":
        if estado == "NA":
            return "No presenta yemas apicales cónicas"
        return "Yemas apicales cónicas largas (> 3 cm)" if estado == "si" else "Yemas apicales cónicas cortas (< 3 cm)"
    if campo == "latex":
        return "Planta con látex presente" if estado == "si" else "Planta sin látex"
    if campo == "particularidades_vegetativas":
        if estado == "ninguna destacada":
            return "Sin particularidades vegetativas adicionales destacadas"
        return f"Particularidad vegetativa: {estado}"
    if campo == "fruto_carnoso":
        if estado == "NA":
            return "Fruto no aplicable"
        return f"Fruto carnoso al madurar" if estado == "si" else "Fruto seco al madurar"
    if campo == "fruto":
        return f"Fruto tipo {estado}" if estado != "NA" else "Sin fruto (gimnospermas)"
    if campo == "inflorescencia":
        return f"Inflorescencia: {estado}" if estado != "NA" else "Sin inflorescencia (gimnospermas)"
    if campo == "simetria_floral":
        return f"Simetría floral {estado}" if estado != "NA" else "Simetría floral no aplicable"
    if campo == "perianto":
        return f"Perianto {estado}" if estado != "NA" else "Perianto no aplicable"
    if campo == "sexualidad_floral":
        return f"Flores {estado}" if estado != "NA" else "Sexualidad floral no aplicable"
    if campo == "sistema_sexual":
        return f"Planta {estado}"
    return f"{campo}: {estado}"


def _formatear_lista_estados(campo, estados, limite=4):
    if campo in CAMPOS_SIMILITUD_ORDENADA:
        estados_ord = sorted(estados, key=lambda e: (obtener_indice_similitud(campo, e), e))
    else:
        estados_ord = sorted(estados)

    if len(estados_ord) == 1:
        return _describir_estado_cat(campo, estados_ord[0])

    if campo == "subtipo_hoja":
        etiquetas = [
            "lámina ordinaria" if e == "NA" else _pluralizar_descriptor_hoja(e)
            for e in estados_ord
        ]
        if len(etiquetas) <= limite:
            return f"Hojas {_unir_es(etiquetas)}"
        return f"Hojas {', '.join(etiquetas[:limite])}, entre otras"

    if len(estados_ord) <= limite:
        unido = _unir_es(estados_ord)
    else:
        if campo in CAMPOS_SIMILITUD_ORDENADA:
            unido = f"{estados_ord[0]} a {estados_ord[-1]} ({', '.join(estados_ord[:2])}, ..., {estados_ord[-1]})"
        else:
            unido = f"{', '.join(estados_ord[:limite])}, entre otros"

    prefijos = {
        "ramificacion_tallo": "Ramificación",
        "suculencia": "Suculencia",
        "suculencia_segura": "Suculencia",
        "filotaxis": "Hojas",
        "forma_hoja": "Forma foliar",
        "forma_foliolo": "Forma del folíolo",
        "textura_enves": "Envés foliar",
        "base_hoja": "Base foliar",
        "apice_hoja": "Ápice foliar",
        "margen_hoja": "Margen foliar",
        "persistencia_hoja": "Follaje",
        "particularidades_vegetativas": "Particularidades vegetativas",
        "fruto": "Fruto tipo",
        "inflorescencia": "Inflorescencia",
        "simetria_floral": "Simetría floral",
        "perianto": "Perianto",
        "sexualidad_floral": "Flores",
        "sistema_sexual": "Planta",
    }
    pref = prefijos.get(campo, campo)
    if campo == "filotaxis":
        return f"Hojas {unido}"
    return f"{pref}: {unido}"


def _describir_par_categorico(campo, set_a, set_b, grupo):
    if len(set_a) == 1 and len(set_b) == 1:
        ea = next(iter(set_a))
        eb = next(iter(set_b))
        desc_a = _describir_estado_cat(campo, ea)
        desc_b = _describir_estado_cat(campo, eb)
        if eb.startswith(f"{ea} y "):
            mod = eb[len(ea) + 3:].strip()
            desc_a = f"{desc_a} no {mod}"
        elif ea.startswith(f"{eb} y "):
            mod = ea[len(eb) + 3:].strip()
            desc_b = f"{desc_b} no {mod}"
        return desc_a, desc_b

    if len(set_b) > 4 and len(set_a) <= 3 and "NA" not in set_a:
        desc_a = _formatear_lista_estados(campo, set_a)
        estados_a = _unir_es(sorted(set_a))
        prefijos_alt = {
            "fruto": "Otro tipo de fruto (distinto de",
            "inflorescencia": "Otra inflorescencia (distinta de",
            "filotaxis": "Otra disposición foliar (distinta de",
            "suculencia": "Otro tipo de suculencia (distinto de",
            "suculencia_segura": "Otro tipo de suculencia (distinto de",
        }
        if campo in prefijos_alt:
            return desc_a, f"{prefijos_alt[campo]} {estados_a})"

    return _formatear_lista_estados(campo, set_a), _formatear_lista_estados(campo, set_b)


def _describir_biparticion_multiestado(campo, set_a, set_b, grupo, es_presencia_unica=False, estado_foco=None):
    if es_presencia_unica and estado_foco is not None:
        if campo == "forma_hoja":
            return (
                f"Forma foliar {estado_foco} (o incluyendo forma {estado_foco})",
                f"Forma foliar nunca {estado_foco}",
            )
        if campo == "forma_foliolo":
            return (
                f"Forma del folíolo {estado_foco} (o incluyendo forma {estado_foco})",
                f"Forma del folíolo nunca {estado_foco}",
            )
        if campo == "base_hoja":
            return (
                f"Base foliar {estado_foco} (al menos en parte)",
                f"Base foliar nunca {estado_foco}",
            )
        if campo == "apice_hoja":
            return (
                f"Ápice foliar {estado_foco} (al menos en parte)",
                f"Ápice foliar nunca {estado_foco}",
            )
        if campo == "margen_hoja":
            return (
                f"Margen foliar {estado_foco} (al menos en parte)",
                f"Margen foliar nunca {estado_foco}",
            )
        if campo == "subtipo_hoja":
            pl = _pluralizar_descriptor_hoja(estado_foco)
            todas_comp = all(sp.get("tipo_hoja") == "compuesta" for sp in grupo)
            base = "Hojas compuestas" if todas_comp else "Hojas simples"
            return (
                f"Hojas {pl} (al menos en parte)",
                f"{base} nunca {pl}",
            )
        if campo == "particularidades_vegetativas":
            return (
                f"Con particularidad: {estado_foco}",
                f"Sin {estado_foco}",
            )

    if campo == "subtipo_hoja":
        todas_comp = all(sp.get("tipo_hoja") == "compuesta" for sp in grupo)
        base = "Hojas compuestas" if todas_comp else "Hojas simples"
        if len(set_b) > 4 and len(set_a) <= 4 and "NA" not in set_a:
            desc_a = _formatear_lista_estados(campo, set_a)
            negs = " y ".join(f"no {_pluralizar_descriptor_hoja(e)}" for e in sorted(set_a))
            return desc_a, f"{base} {negs}"

    if len(set_b) > 4 and len(set_a) <= 3 and "NA" not in set_a:
        desc_a = _formatear_lista_estados(campo, set_a)
        estados_a = _unir_es(sorted(set_a))
        if campo == "forma_hoja":
            return desc_a, f"Forma foliar distinta de {estados_a}"
        if campo == "forma_foliolo":
            return desc_a, f"Forma del folíolo distinta de {estados_a}"
        if campo == "base_hoja":
            return desc_a, f"Base foliar distinta de {estados_a}"
        if campo == "apice_hoja":
            return desc_a, f"Ápice foliar distinto de {estados_a}"
        if campo == "margen_hoja":
            return desc_a, f"Margen foliar distinto de {estados_a}"
        if campo == "particularidades_vegetativas":
            return desc_a, f"Otras particularidades vegetativas (sin {estados_a})"

    return _formatear_lista_estados(campo, set_a), _formatear_lista_estados(campo, set_b)


def _ordenar_ramas_menor_primero(ga, desc_a, gb, desc_b):
    if len(ga) > len(gb):
        return gb, desc_b, ga, desc_a
    return ga, desc_a, gb, desc_b


def _resumir_rango_grupo(subgrupo, campo, tipo):
    mins, maxs = [], []
    todos_pares = True
    for sp in subgrupo:
        if tipo == "num_m":
            r = sp.get(campo)
            todos_pares = False
        elif tipo == "num_fol":
            raw = str(sp.get(campo, ""))
            if "par" not in raw.lower():
                todos_pares = False
            r = parsear_rango_numerico(raw, multiplicar_pares=True)
        else:
            r = parsear_rango_numerico(sp.get(campo), multiplicar_pares=False)
            todos_pares = False
        if r is not None:
            mins.append(r[0])
            maxs.append(r[1])

    if not mins:
        return ""

    vmin, vmax = min(mins), max(maxs)
    if tipo == "num_cm":
        return f"{vmin:g} cm" if vmin == vmax else f"{vmin:g}-{vmax:g} cm"
    if tipo == "num_m":
        return f"{vmin:g} m" if vmin == vmax else f"{vmin:g}-{vmax:g} m"

    if todos_pares:
        pmin, pmax = vmin / 2.0, vmax / 2.0
        if pmin == pmax:
            return f"{pmin:g} {'par' if pmin == 1 else 'pares'}"
        return f"{pmin:g}-{pmax:g} pares"
    return f"{vmin:g} unidades" if vmin == vmax else f"{vmin:g}-{vmax:g} unidades"


# ==============================================================================
# CONTROL DE CONTRADICCIONES EN CARACTERES MULTI-ESTADO
# ==============================================================================
# En caracteres multi-estado (forma_hoja, forma_foliolo, margen_hoja, base_hoja,
# apice_hoja, subtipo_hoja, particularidades_vegetativas), una especie puede
# presentar simultáneamente dos o más estados (ej. 'entero o dentado').
#
# Cuando existe una partición estrictamente disjunta (Paso 1), todas las
# especies de la rama 'a' tienen sus estados dentro de un conjunto A y todas las
# de la rama 'b' dentro de un conjunto disjunto B (A ∩ B = ∅). Por lo tanto,
# ninguna copla subordinada podrá presentar un estado que contradiga la
# decisión tomada en la copla superior.
#
# En cambio, cuando no existe partición disjunta y se recurre al Paso 2
# (separar por presencia 'al menos en parte' de un estado foco 'e' vs 'nunca e'),
# la rama que contiene a 'e' puede incluir especies con estados adicionales
# distintos de 'e'. Si esa rama tiene elementos subordinados (> 1 especie),
# en las coplas inferiores aparecerán estados que contradicen visualmente la
# decisión tomada (ej. 'entero (al menos en parte)' -> 'dentado').
#
# Procedimiento implementado:
#   1. En la primera pasada de buscar_mejor_biparticion (permitir_contradiccion=False),
#      solo se aceptan biparticiones multi-estado estrictamente disjuntas (Paso 1),
#      descartando cualquier carácter multi-estado que requiera Paso 2 con
#      solapamiento para que el algoritmo avance a los siguientes criterios en
#      CRITERIOS_PRIORIDAD.
#   2. Únicamente si ningún otro carácter en toda la lista de prioridad logra
#      dividir el grupo (segunda pasada con permitir_contradiccion=True), se
#      habilita el Paso 2 como último recurso para evitar grupos sin resolver.
# ==============================================================================

def _bipartir_por_similitud(grupo, campo, permitir_contradiccion=True):
    """
    Bipartición guiada por similitud continua para forma_hoja, forma_foliolo y
    margen_hoja. Si permitir_contradiccion=False, solo devuelve cortes contiguos
    estrictamente disjuntos (Paso 1) y omite el Paso 2 (presencia/ausencia).
    """
    n = len(grupo)
    conjuntos = [sp[f"{campo}_estados"] for sp in grupo]
    if any("DD" in c or "NA" in c for c in conjuntos):
        return None

    universo = sorted(
        {e for c in conjuntos for e in c},
        key=lambda e: (obtener_indice_similitud(campo, e), e),
    )
    if len(universo) < 2:
        return None

    # Paso 1: Cortes contiguos disjuntos (sin contradicción posible en subordinados)
    mejor_corte = None
    mejor_score = None
    for i in range(1, len(universo)):
        set_izq = set(universo[:i])
        set_der = set(universo[i:])
        ga = [sp for sp in grupo if sp[f"{campo}_estados"] <= set_izq]
        gb = [sp for sp in grupo if sp[f"{campo}_estados"] <= set_der]
        if len(ga) + len(gb) == n and len(ga) >= 1 and len(gb) >= 1:
            diff = abs(len(ga) - len(gb))
            brecha = (
                obtener_indice_similitud(campo, universo[i])
                - obtener_indice_similitud(campo, universo[i - 1])
            )
            score = (diff, -brecha)
            if mejor_score is None or score < mejor_score:
                mejor_score = score
                mejor_corte = (set_izq, set_der, ga, gb)

    if mejor_corte is not None:
        set_a, set_b, ga, gb = mejor_corte
        if len(ga) > len(gb):
            ga, gb = gb, ga
            set_a, set_b = set_b, set_a
        desc_a, desc_b = _describir_biparticion_multiestado(campo, set_a, set_b, grupo)
        return ga, desc_a, gb, desc_b

    # Si no se permiten contradicciones en subordinados, descartar Paso 2
    if not permitir_contradiccion:
        return None

    # Paso 2 (último recurso): separación por presencia vs ausencia de estado extremo
    candidatos_extremos = [universo[0], universo[-1]]
    mejor_ext = None
    mejor_diff = n + 1
    for e in candidatos_extremos + universo[1:-1]:
        ga = [sp for sp in grupo if e in sp[f"{campo}_estados"]]
        gb = [sp for sp in grupo if e not in sp[f"{campo}_estados"]]
        if len(ga) >= 1 and len(gb) >= 1:
            diff = abs(len(ga) - len(gb))
            if e in candidatos_extremos:
                diff -= 0.1
            if diff < mejor_diff:
                mejor_diff = diff
                mejor_ext = (e, ga, gb)

    if mejor_ext is not None:
        e, ga, gb = mejor_ext
        desc_a, desc_b = _describir_biparticion_multiestado(
            campo, {e}, set(universo) - {e}, grupo,
            es_presencia_unica=True, estado_foco=e,
        )
        return _ordenar_ramas_menor_primero(ga, desc_a, gb, desc_b)

    return None


def _bipartir_multiestado(grupo, campo, permitir_contradiccion=True):
    """
    Despacha la bipartición multi-estado. Cuando permitir_contradiccion=False,
    descarta el carácter si no admite partición estrictamente disjunta (Paso 1)
    para evitar estados contradictorios en las ramas subordinadas.
    """
    if campo in CAMPOS_SIMILITUD_ORDENADA:
        return _bipartir_por_similitud(
            grupo, campo, permitir_contradiccion=permitir_contradiccion
        )

    n = len(grupo)
    conjuntos = [sp[f"{campo}_estados"] for sp in grupo]
    if any("DD" in c for c in conjuntos):
        return None
    if campo in CAMPOS_EXCLUIR_NA and any("NA" in c for c in conjuntos):
        return None

    universo = sorted({e for c in conjuntos for e in c})
    if len(universo) < 2:
        return None

    # Paso 1: Partición disjunta por componentes conexos de co-ocurrencia
    ady = {e: set() for e in universo}
    for c in conjuntos:
        lista_c = list(c)
        for i in range(len(lista_c)):
            for j in range(i + 1, len(lista_c)):
                ady[lista_c[i]].add(lista_c[j])
                ady[lista_c[j]].add(lista_c[i])

    componentes = []
    visitados = set()
    for e in universo:
        if e in visitados:
            continue
        comp = set()
        pila = [e]
        while pila:
            curr = pila.pop()
            if curr in visitados:
                continue
            visitados.add(curr)
            comp.add(curr)
            pila.extend(ady[curr] - visitados)
        cnt_sp = sum(1 for c in conjuntos if c & comp)
        componentes.append((comp, cnt_sp))

    if len(componentes) >= 2:
        componentes.sort(key=lambda x: -x[1])
        mejor = None
        mejor_diff = n + 1

        for comp, cnt in componentes:
            diff = abs((n - cnt) - cnt)
            if diff < mejor_diff:
                mejor_diff = diff
                mejor = (comp, set(universo) - comp)

        acum_set = set()
        acum_cnt = 0
        for comp, cnt in componentes[:-1]:
            acum_set |= comp
            acum_cnt += cnt
            diff = abs((n - acum_cnt) - acum_cnt)
            if diff < mejor_diff:
                mejor_diff = diff
                mejor = (set(acum_set), set(universo) - set(acum_set))

        set_a, set_b = mejor
        ga = [sp for sp in grupo if sp[f"{campo}_estados"] <= set_a]
        gb = [sp for sp in grupo if sp[f"{campo}_estados"] <= set_b]
        if len(ga) + len(gb) == n and len(ga) >= 1 and len(gb) >= 1:
            if len(ga) > len(gb):
                ga, gb = gb, ga
                set_a, set_b = set_b, set_a
            desc_a, desc_b = _describir_biparticion_multiestado(campo, set_a, set_b, grupo)
            return ga, desc_a, gb, desc_b

    # Si no se permiten contradicciones en subordinados, descartar Paso 2
    if not permitir_contradiccion:
        return None

    # Paso 2 (último recurso): presencia vs ausencia de un estado atómico
    mejor_estado = None
    mejor_diff = n + 1
    for e in universo:
        if e in ("NA", "ninguna destacada"):
            continue
        ga = [sp for sp in grupo if e in sp[f"{campo}_estados"]]
        gb = [sp for sp in grupo if e not in sp[f"{campo}_estados"]]
        if len(ga) >= 1 and len(gb) >= 1:
            diff = abs(len(ga) - len(gb))
            if diff < mejor_diff:
                mejor_diff = diff
                mejor_estado = (e, ga, gb)

    if mejor_estado is not None:
        e, ga, gb = mejor_estado
        desc_a, desc_b = _describir_biparticion_multiestado(
            campo, {e}, set(universo) - {e}, grupo,
            es_presencia_unica=True, estado_foco=e,
        )
        return _ordenar_ramas_menor_primero(ga, desc_a, gb, desc_b)

    return None


def _buscar_biparticion_en_pasada(grupo, permitir_contradiccion):
    """
    Evalúa CRITERIOS_PRIORIDAD en orden estricto. Cuando permitir_contradiccion es
    False, omite cualquier carácter multi-estado que no admita partición disjunta.
    """
    n = len(grupo)
    for prioridad, tipo, campo, etiqueta in CRITERIOS_PRIORIDAD:
        if tipo == "multi":
            res = _bipartir_multiestado(
                grupo, campo, permitir_contradiccion=permitir_contradiccion
            )
            if res is not None:
                ga, desc_a, gb, desc_b = res
                ga, desc_a, gb, desc_b = _ordenar_ramas_menor_primero(ga, desc_a, gb, desc_b)
                return ga, desc_a, gb, desc_b, etiqueta
            continue

        if tipo == "cat":
            valores = [sp[campo] for sp in grupo]
            if any(v == "DD" for v in valores):
                continue
            if campo in CAMPOS_EXCLUIR_NA and any(v == "NA" for v in valores):
                continue
            estados = sorted(set(valores))
            if len(estados) < 2:
                continue

            if len(estados) == 2:
                e_a, e_b = estados[0], estados[1]
                if set(estados) == {"si", "no"}:
                    e_a, e_b = "si", "no"
                elif "NA" in estados:
                    otro = [e for e in estados if e != "NA"][0]
                    e_a, e_b = "NA", otro
                ga = [sp for sp in grupo if sp[campo] == e_a]
                gb = [sp for sp in grupo if sp[campo] == e_b]
                if len(ga) > len(gb):
                    ga, gb = gb, ga
                    e_a, e_b = e_b, e_a
                desc_a, desc_b = _describir_par_categorico(campo, {e_a}, {e_b}, grupo)
                return ga, desc_a, gb, desc_b, etiqueta

            conteos = Counter(valores)
            estados_ordenados = [e for e, _ in conteos.most_common()]
            mejor = None
            mejor_diff = n + 1

            for e in estados_ordenados:
                c = conteos[e]
                diff = abs((n - c) - c)
                if diff < mejor_diff:
                    mejor_diff = diff
                    mejor = ({e}, set(estados_ordenados) - {e})

            acum_set = set()
            acum_cnt = 0
            for e in estados_ordenados[:-1]:
                acum_set.add(e)
                acum_cnt += conteos[e]
                diff = abs((n - acum_cnt) - acum_cnt)
                if diff < mejor_diff:
                    mejor_diff = diff
                    mejor = (set(acum_set), set(estados_ordenados) - set(acum_set))

            set_a, set_b = mejor
            ga = [sp for sp in grupo if sp[campo] in set_a]
            gb = [sp for sp in grupo if sp[campo] in set_b]
            if len(ga) > len(gb):
                ga, gb = gb, ga
                set_a, set_b = set_b, set_a
            desc_a, desc_b = _describir_par_categorico(campo, set_a, set_b, grupo)
            return ga, desc_a, gb, desc_b, etiqueta

        else:
            rangos = []
            valido = True
            for sp in grupo:
                if tipo == "num_m":
                    r = sp.get(campo)
                elif tipo == "num_fol":
                    r = parsear_rango_numerico(sp.get(campo), multiplicar_pares=True)
                else:
                    r = parsear_rango_numerico(sp.get(campo), multiplicar_pares=False)
                if r is None:
                    valido = False
                    break
                rangos.append((sp, r[0], r[1]))

            if not valido:
                continue

            candidatos_t = sorted(set(r[2] for r in rangos))
            mejor_corte = None
            mejor_diff = n + 1

            for t in candidatos_t[:-1]:
                ga = [r[0] for r in rangos if r[2] <= t]
                gb = [r[0] for r in rangos if r[1] > t]
                if len(ga) + len(gb) == n and len(ga) >= 1 and len(gb) >= 1:
                    diff = abs(len(ga) - len(gb))
                    if diff < mejor_diff:
                        mejor_diff = diff
                        mejor_corte = (t, ">", ga, gb)

            if mejor_corte is None:
                for t in candidatos_t[:-1]:
                    ga = [r[0] for r in rangos if r[2] <= t and r[1] < t]
                    gb = [r[0] for r in rangos if r[1] >= t and r[2] > t]
                    if len(ga) + len(gb) == n and len(ga) >= 1 and len(gb) >= 1:
                        diff = abs(len(ga) - len(gb))
                        if diff < mejor_diff:
                            mejor_diff = diff
                            mejor_corte = (t, "≥", ga, gb)

            if mejor_corte is not None:
                t, op_sup, ga, gb = mejor_corte
                t_fmt = f"{t:g}"
                rango_a = _resumir_rango_grupo(ga, campo, tipo)
                rango_b = _resumir_rango_grupo(gb, campo, tipo)

                if tipo == "num_cm":
                    desc_a = f"{etiqueta} ≤ {t_fmt} cm ({rango_a})"
                    desc_b = f"{etiqueta} {op_sup} {t_fmt} cm ({rango_b})"
                elif tipo == "num_fol":
                    desc_a = f"{etiqueta} ≤ {t_fmt} unidades ({rango_a})"
                    desc_b = f"{etiqueta} {op_sup} {t_fmt} unidades ({rango_b})"
                else:
                    desc_a = f"{etiqueta} ≤ {t_fmt} m ({rango_a})"
                    desc_b = f"{etiqueta} {op_sup} {t_fmt} m ({rango_b})"
                ga, desc_a, gb, desc_b = _ordenar_ramas_menor_primero(ga, desc_a, gb, desc_b)
                return ga, desc_a, gb, desc_b, etiqueta

    return None


def buscar_mejor_biparticion(grupo):
    """
    Busca la mejor bipartición en dos pasadas:
      1) Pasada estricta (sin contradicción en subordinados): descarta caracteres
         multi-estado con solapamiento y avanza a los siguientes criterios.
      2) Pasada de respaldo (último recurso): solo se ejecuta si ningún otro
         carácter disponible logró dividir el grupo.
    """
    n = len(grupo)
    if n < 2:
        return None

    res = _buscar_biparticion_en_pasada(grupo, permitir_contradiccion=False)
    if res is not None:
        return res

    return _buscar_biparticion_en_pasada(grupo, permitir_contradiccion=True)


# ==============================================================================
# CONSTRUCCIÓN DEL ÁRBOL DICOTÓMICO
# ==============================================================================

def construir_clave_dicotomica(submatriz, parte="A"):
    grupos_sin_resolver = []
    especies_resueltas = 0
    contador_id = [0]

    def siguiente_id():
        contador_id[0] += 1
        return contador_id[0]

    def procesar_nodo(grupo):
        nonlocal especies_resueltas
        if len(grupo) == 1:
            especies_resueltas += 1
            return {"tipo": "especie", "especie": grupo[0]}

        bipart = buscar_mejor_biparticion(grupo)
        if bipart is None:
            especies_ord = sorted(grupo, key=lambda x: x["nombre_cientifico"])
            grupos_sin_resolver.append(especies_ord)
            return {"tipo": "sin_resolver", "especies": especies_ord}

        ga, desc_a, gb, desc_b, criterio = bipart
        nodo_id = siguiente_id()
        rama_a = procesar_nodo(ga)
        rama_b = procesar_nodo(gb)

        return {
            "tipo": "copla",
            "id": nodo_id,
            "criterio": criterio,
            "a_desc": desc_a,
            "a_dest": rama_a,
            "b_desc": desc_b,
            "b_dest": rama_b,
        }

    def construir_raiz():
        nonlocal especies_resueltas
        if not submatriz:
            return None
        if len(submatriz) == 1:
            especies_resueltas = 1
            return {"tipo": "especie", "especie": submatriz[0]}

        if parte == "A":
            ga = [sp for sp in submatriz if sp["subtipo_hoja_estados"] == {"NA"}]
            gb = [sp for sp in submatriz if sp["subtipo_hoja_estados"] != {"NA"}]
            desc_a = "Hojas simples con lámina desarrollada"
            desc_b = "Hojas simples aciculares, escuamiformes, reducidas o plantas sin hojas aparentes"
        else:
            ga = [sp for sp in submatriz if sp["subtipo_hoja_estados"] & {"bipinnada", "tripinnada"}]
            gb = [sp for sp in submatriz if not (sp["subtipo_hoja_estados"] & {"bipinnada", "tripinnada"})]
            desc_a = "Hojas compuestas bipinnadas o tripinnadas"
            desc_b = "Hojas compuestas no bipinnadas y no tripinnadas"

        if ga and gb:
            ga, desc_a, gb, desc_b = _ordenar_ramas_menor_primero(ga, desc_a, gb, desc_b)
            nodo_id = siguiente_id()
            rama_a = procesar_nodo(ga)
            rama_b = procesar_nodo(gb)
            return {
                "tipo": "copla",
                "id": nodo_id,
                "criterio": "Tipo y morfología de la hoja",
                "a_desc": desc_a,
                "a_dest": rama_a,
                "b_desc": desc_b,
                "b_dest": rama_b,
            }
        return procesar_nodo(submatriz)

    raiz = construir_raiz()

    stats = {
        "total_especies": len(submatriz),
        "resueltas_unicas": especies_resueltas,
        "grupos_sin_resolver": len(grupos_sin_resolver),
        "especies_en_grupos": sum(len(g) for g in grupos_sin_resolver),
        "total_coplas": contador_id[0],
        "lista_grupos_sin_resolver": grupos_sin_resolver,
    }
    return raiz, stats


def renderizar_destino(dest):
    if dest["tipo"] == "copla":
        return f"**{dest['id']}**"
    if dest["tipo"] == "especie":
        return dest["especie"]["etiqueta_especie"]
    lista = "; ".join(sp["etiqueta_especie"] for sp in dest["especies"])
    return f"**Grupo sin resolver ({len(dest['especies'])} especies):** {lista}"


def renderizar_arbol_indentado(nodo, nivel=0, sangria_unidad="\u00a0\u00a0\u00a0"):
    if nodo is None:
        return []

    lineas = []
    if nodo["tipo"] == "especie":
        lineas.append(f"{sangria_unidad * nivel}{nodo['especie']['etiqueta_especie']}")
        lineas.append("")
        return lineas

    if nodo["tipo"] == "sin_resolver":
        lista = "; ".join(sp["etiqueta_especie"] for sp in nodo["especies"])
        lineas.append(
            f"{sangria_unidad * nivel}**Grupo sin resolver ({len(nodo['especies'])} especies):** {lista}"
        )
        lineas.append("")
        return lineas

    prefijo = sangria_unidad * nivel
    dest_a = renderizar_destino(nodo["a_dest"])
    lineas.append(f"{prefijo}**{nodo['id']}a.** {nodo['a_desc']} ... {dest_a}")
    lineas.append("")
    if nodo["a_dest"]["tipo"] == "copla":
        lineas.extend(renderizar_arbol_indentado(nodo["a_dest"], nivel + 1, sangria_unidad))

    dest_b = renderizar_destino(nodo["b_dest"])
    lineas.append(f"{prefijo}**{nodo['id']}b.** {nodo['b_desc']} ... {dest_b}")
    lineas.append("")
    if nodo["b_dest"]["tipo"] == "copla":
        lineas.extend(renderizar_arbol_indentado(nodo["b_dest"], nivel + 1, sangria_unidad))

    return lineas


def dividir_partes_a_y_b(matriz):
    parte_a, parte_b = [], []
    for sp in matriz:
        tipo = normalizar_ascii(sp.get("tipo_hoja", ""))
        if tipo == "compuesta":
            parte_b.append(sp)
        else:
            parte_a.append(sp)
    return parte_a, parte_b


def generar_markdown_clave(matriz, archivo_xml, ruta_md_salida, ruta_csv_matriz=None):
    parte_a, parte_b = dividir_partes_a_y_b(matriz)
    raiz_a, stats_a = construir_clave_dicotomica(parte_a, parte="A")
    raiz_b, stats_b = construir_clave_dicotomica(parte_b, parte="B")

    total_esp = stats_a["total_especies"] + stats_b["total_especies"]
    total_res = stats_a["resueltas_unicas"] + stats_b["resueltas_unicas"]
    total_grp = stats_a["grupos_sin_resolver"] + stats_b["grupos_sin_resolver"]
    total_esp_grp = stats_a["especies_en_grupos"] + stats_b["especies_en_grupos"]
    total_coplas = stats_a["total_coplas"] + stats_b["total_coplas"]

    lineas = [
        "# Clave Dicotómica para la Identificación de Especies Arbóreas",
        "",
        f"Clave generada automáticamente a partir de la matriz de datos extraída de `{os.path.basename(archivo_xml)}`. La clave se divide en **Parte A** (hojas simples, reducidas o sin hojas aparentes) y **Parte B** (hojas compuestas), cada una con enumeración independiente desde `1a/1b`, sangría progresiva en el margen izquierdo y ordenando en cada dicotomía la rama con menor número de especies en la tesa (`a`) y la mayor en la antítesa (`b`).",
        "",
        "## 1. Resumen de la Matriz, Criterios de Prioridad y Grupos Sin Resolver",
        "",
        "La construcción de las coplas respeta el orden de evaluación configurado en la clave base e incorpora agrupación por similitud geométrica para `<forma_hoja>` y `<forma_foliolo>`, gradiente morfológico para `<margen_hoja>` (de entero/lineal a dentado y lobulado) y los rasgos adicionales (`<textura_enves>`, `<base_hoja>`, `<apice_hoja>`, `<largo_peciolo>`, `<espinas_pareadas>` y `<espinas_solitarias>`), omitiendo automáticamente cualquier carácter con `NA` y descartando caracteres multi-estado con solapamiento mientras existan otros criterios sin contradicción en los elementos subordinados.",
        "",
        "| Indicador | Parte A (Simples / reducidas) | Parte B (Compuestas) | Total |",
        "| :--- | :---: | :---: | :---: |",
        f"| Especies evaluadas | {stats_a['total_especies']} | {stats_b['total_especies']} | **{total_esp}** |",
        f"| Especies identificadas de forma única | {stats_a['resueltas_unicas']} | {stats_b['resueltas_unicas']} | **{total_res}** |",
        f"| Grupos sin resolver | {stats_a['grupos_sin_resolver']} ({stats_a['especies_en_grupos']} spp.) | {stats_b['grupos_sin_resolver']} ({stats_b['especies_en_grupos']} spp.) | **{total_grp}** ({total_esp_grp} spp.) |",
        f"| Coplas dicotómicas generadas | {stats_a['total_coplas']} | {stats_b['total_coplas']} | **{total_coplas}** |",
        "",
    ]

    if ruta_csv_matriz:
        lineas.append(f"Matriz de datos exportada en: `{os.path.basename(ruta_csv_matriz)}`.")
        lineas.append("")

    lineas.extend([
        "### 1.1. Grupos Sin Resolver",
        "",
    ])
    todos_sin_resolver = (
        [("Parte A", g) for g in stats_a["lista_grupos_sin_resolver"]]
        + [("Parte B", g) for g in stats_b["lista_grupos_sin_resolver"]]
    )
    if todos_sin_resolver:
        lineas.append(
            "Los siguientes conjuntos comparten exactamente los mismos estados en los criterios morfológicos y reproductivos disponibles, por lo que requieren caracteres adicionales para su separación:"
        )
        lineas.append("")
        for idx, (parte_lbl, grp) in enumerate(todos_sin_resolver, start=1):
            nombres = "; ".join(sp["etiqueta_especie"] for sp in grp)
            lineas.append(f"{idx}. **{parte_lbl} ({len(grp)} especies):** {nombres}")
        lineas.append("")
    else:
        lineas.append("Todas las especies quedaron resueltas de forma única con los caracteres disponibles.")
        lineas.append("")

    lineas.extend([
        "## 2. Clave Dicotómica",
        "",
        "### 2.1. Parte A: Plantas con hojas simples, reducidas o sin hojas aparentes",
        "",
    ])
    lineas.extend(renderizar_arbol_indentado(raiz_a, nivel=0))

    lineas.extend([
        "### 2.2. Parte B: Plantas con hojas compuestas",
        "",
    ])
    lineas.extend(renderizar_arbol_indentado(raiz_b, nivel=0))

    with open(ruta_md_salida, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))

    print(f"Clave dicotómica generada en: {ruta_md_salida}")
    print(
        f"Parte A: {stats_a['total_especies']} spp. ({stats_a['resueltas_unicas']} resueltas, {stats_a['total_coplas']} coplas) | "
        f"Parte B: {stats_b['total_especies']} spp. ({stats_b['resueltas_unicas']} resueltas, {stats_b['total_coplas']} coplas)"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Construye una matriz de datos desde Fichas_XML y genera una clave dicotómica en Markdown."
    )
    parser.add_argument(
        "xml_entrada",
        nargs="?",
        default="fichas_arboles.xml",
        help="Ruta al archivo XML maestro de fichas (por defecto: fichas_arboles.xml).",
    )
    parser.add_argument(
        "-o", "--out",
        default="clave_dicotomica.md",
        help="Ruta del archivo Markdown de salida (por defecto: clave_dicotomica.md).",
    )
    parser.add_argument(
        "--csv-matriz",
        default=None,
        help="Ruta opcional para guardar la matriz de datos extraída en CSV.",
    )
    args = parser.parse_args()

    matriz_datos = construir_matriz_desde_xml(args.xml_entrada)
    if args.csv_matriz:
        exportar_matriz_csv(matriz_datos, args.csv_matriz)
        print(f"Matriz de datos guardada en: {args.csv_matriz}")

    generar_markdown_clave(
        matriz_datos,
        args.xml_entrada,
        args.out,
        ruta_csv_matriz=args.csv_matriz,
    )
