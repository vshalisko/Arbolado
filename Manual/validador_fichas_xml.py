import argparse
import os
import re
from collections import Counter
from datetime import datetime
from lxml import etree

# ==============================================================================
# DICCIONARIOS CONTROLADOS Y REGLAS DE VALIDACIÓN (BLOQUE PRINCIPAL)
# ==============================================================================

FRECUENCIA_PERMITIDA = {
    "Especie muy frecuente",
    "Especie frecuente",
    "Especie escasa",
    "Especie muy escasa",
}

UICN_PERMITIDOS = {
    "LC (preocupación menor)",
    "NT (casi amenazada)",
    "VU (vulnerable)",
    "EN (en peligro)",
    "CR (en peligro crítico)",
    "EW (extinta en estado silvestre)",
    "EX (extinta)",
    "DD (datos insuficientes)",
    "NE (no evaluada)",
}

NOM059_PERMITIDOS = {
    "P (en peligro de extinción endémica)",
    "P (en peligro de extinción no endémica)",
    "A (amenazada endémica)",
    "A (amenazada no endémica)",
    "Pr (sujeta a protección especial endémica)",
    "Pr (sujeta a protección especial no endémica)",
    "E (probablemente extinta en el medio silvestre endémica)",
}

CUS_VALIDOS = {
    "CUAAD",
    "CUCBA",
    "CUCEA",
    "CUCEI",
    "CUCS",
    "CUCSH",
    "CUGuadalajara",
    "CUTonala",
}

TAGS_DIVERGENTES = {
    "procedencia_geografica": "origen",
    "estatus_en_la_lista_roja_uicn": "lista_roja_uicn",
    "otros_nombres_comunes": "nombres_comunes",
}

# Límites máximos razonables de caracteres por apartado (calibrados con Fichas_XML)
# para evitar desbordamientos de formato en la compilación a HTML.
# Superar estos límites genera un error no bloqueante (advertencia).
LIMITES_LONGITUD = {
    # Metadatos y etiquetas superiores
    "titulo_documento": 45,
    "tipo_hojas": 55,
    # Taxonomía
    "nombre_comun": 45,
    "nombre_cientifico": 45,
    "autor_taxonomico": 55,
    "nombre_completo": 90,
    # Datos y características
    "familia": 45,
    "sinonimos": 140,
    "nombres_comunes": 120,
    "otros_nombres_comunes": 120,
    "origen": 100,
    "altura": 65,
    "hojas": 200,
    "estructuras_reproductivas": 210,
    "floracion": 50,
    "polinizacion": 50,
    "fructificacion": 70,
    "dispersion_de_semillas": 70,
    # Notas, imágenes y referencias
    "notas": 300,
    "pie_de_foto": 85,
    "referencia": 240,
}

# ==============================================================================
# DICCIONARIOS Y UNIVERSO DE VALORES PARA <datos_adicionales> (NO BLOQUEANTES)
# Todos contemplan "DD" (datos insuficientes) y, cuando aplica, "NA".
# ==============================================================================

ORDEN_DATOS_ADICIONALES = [
    "supergrupo",
    "ruderal",
    "medicinal",
    "tipo_hoja",
    "subtipo_hoja",
    "persistencia_hoja",
    "forma_hoja",
    "peciolo",
    "margen_hoja",
    "foliolos_prim_numero",
    "largo_hoja",
    "largo_foliolo",
    "sistema_sexual",
    "inflorescencia",
    "simetria_floral",
    "perianto",
    "sexualidad_floral",
    "fruto",
    "largo_estrobilos_fem",
    "espinas",
    "latex",
]

DA_SUPERGRUPO = {
    "Angiospermas basales",
    "Eudicotiledóneas astéridas",
    "Eudicotiledóneas basales",
    "Eudicotiledóneas rósidas",
    "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Gimnospermas",
    "Monocotiledóneas",
    "Helechos",
}

DA_BINARIO = {"si", "no", "DD"}
DA_BINARIO_NA = {"si", "no", "NA", "DD"}

DA_TIPO_HOJA = {"simple", "compuesta", "NA", "DD"}

DA_SUBTIPO_HOJA = {
    "NA",
    "DD",
    "acicular",
    "bigeminada",
    "bilobada",
    "bipinnada",
    "bipinnada a tripinnada",
    "escuamiforme",
    "imparipinnada",
    "lineal",
    "lobulada",
    "palmadopartida",
    "palmaticompuesta",
    "palmatilobulada",
    "paripinnada",
    "pinnada",
    "pinnada o pinnatífida",
    "reducida a espinas",
    "trifoliolada",
    "tripinnada",
}

DA_PERSISTENCIA_HOJA = {"perenne", "caduca", "parcialmente caduca", "NA", "DD"}

DA_FORMA_HOJA = {
    "NA",
    "DD",
    "acicular",
    "bilobada",
    "elíptica",
    "elíptica a elíptico-oblonga",
    "elíptica a estrechamente ovada",
    "elíptica a lanceolada",
    "elíptica a oblonga",
    "elíptica a oblongo-lanceolada",
    "elíptica a oblongo-obovada",
    "elíptica a obovada",
    "elíptica a ovada",
    "elíptico-oblonga",
    "escuamiforme",
    "lanceolada",
    "lanceolada a elíptica",
    "lanceolada a linear",
    "lanceolada a oblonga",
    "lanceolada a obovada",
    "lanceolada a ovada",
    "linear",
    "linear a lanceolada",
    "linear a linear-lanceolada",
    "linear-lanceolada",
    "linear-oblonga",
    "lobulada",
    "oblanceolada a oblonga",
    "oblonga",
    "oblonga a elíptica",
    "oblonga a lanceolada",
    "oblonga a ovada",
    "oblongo-elíptica",
    "oblongo-lanceolada",
    "oblongo-linear",
    "oblongo-ovada",
    "obovada",
    "obovada a elíptica",
    "obovada a espatulada",
    "obovada a oblanceolada",
    "obovado-oblonga a elíptica",
    "orbicular a anchamente ovada",
    "ovada",
    "ovada a cordada",
    "ovada a elíptica",
    "ovada a lanceolada",
    "ovada a oblonga",
    "ovada a oblongo-lanceolada",
    "ovada a orbicular",
    "ovada a ovado-oblonga",
    "ovada a suborbicular",
    "ovada, elíptica o lanceolada",
    "ovado-elíptica",
    "ovado-lanceolada",
    "palmadopartida",
    "palmatilobulada",
    "pandurada (lira)",
    "pinnatífida (lóbulos oblongos)",
    "reducida a espinas",
    "rómbico-ovada",
    "suborbicular a ovada",
    "triangular (cola de pez)",
    "triangular-lanceolada",
}

DA_MARGEN_HOJA = {
    "NA",
    "DD",
    "aserrado",
    "crenado",
    "crenado-aserrado",
    "dentado",
    "dentado o lobulado",
    "dentado-aserrado",
    "dentado-glanduloso",
    "denticulado",
    "entero",
    "entero",
    "entero a aserrado",
    "entero a crenulado",
    "entero a repando",
    "entero a sinuado-lobado",
    "entero o aserrado",
    "entero o dentado",
    "entero o lobado",
    "entero o ondulado",
    "entero y revoluto",
    "escabroso",
    "espinoso en la base",
    "irregular",
    "lobulado",
    "ondulado",
    "serrulado",
}

DA_SISTEMA_SEXUAL = {
    "monoica",
    "dioica",
    "NA",
    "DD",
}

DA_INFLORESCENCIA = {
    "NA",
    "DD",
    "amentos cilíndricos",
    "amentos colgantes (estaminadas) / flores solitarios o en pares (pistiladas)",
    "ciatios solitarios o en grupos",
    "cima corimbosa terminal",
    "cimas corimbosas de ciatios",
    "cimas corimbosas terminales",
    "cimas dicotómicas",
    "cimas dicotómicas de ciatios",
    "cimas escorpioides",
    "cimas fasciculadas axilares",
    "cimas laterales",
    "cimas paucifloras",
    "cimas terminales",
    "cimas umbeliformes",
    "corimbos",
    "corimbos compuestos de capítulos",
    "corimbos o fascículos de cabezuelas globosas",
    "dicasio",
    "espigas",
    "espigas (estaminadas) / cabezuelas globosas (pistiladas)",
    "espigas axilares",
    "espigas cilíndricas",
    "espigas terminales (estaminadas) / flores solitarios (pistiladas)",
    "espádice ramificado (estaminadas) / cabezuela globosa (pistiladas)",
    "fascículos axilares (racimos cortos)",
    "fascículos axilares de cabezuelas globosas",
    "fascículos axilares o racimos de cabezuelas globosas",
    "fascículos de ciatios",
    "flores solitarios",
    "flores solitarios o en cimas paucifloras",
    "flores solitarios o en fascículos",
    "flores solitarios o en grupos",
    "flores solitarios o en grupos axilares",
    "flores solitarios o en pares",
    "flores solitarios o en racimos cortos",
    "flores solitarios o en racimos paucifloros",
    "panícula (tirso) terminal",
    "panícula de glomérulos",
    "panícula de pseudoespículas",
    "panícula de racimos de cabezuelas",
    "panícula de umbelas",
    "panícula laxa terminal",
    "panícula racemosa",
    "panícula terminal",
    "panícula terminal de umbelas",
    "panículas",
    "panículas (espigas) colgantes",
    "panículas axilares",
    "panículas axilares (estaminadas) / flores solitarios o en fascículos axilares (pistiladas)",
    "panículas colgantes",
    "panículas corimbosas terminales",
    "panículas cortas",
    "panículas laxas",
    "panículas o racimos de cabezuelas globosas",
    "panículas ramificadas",
    "panículas terminales",
    "racimo terminal",
    "racimos",
    "racimos cimosos axilares y terminales",
    "racimos colgantes",
    "racimos colgantes de cabezuelas globosas",
    "racimos de cabezuelas (estaminadas) / cabezuelas globosas solitarias (pistiladas)",
    "racimos o panículas axilares de cabezuelas globosas",
    "racimos paucifloros",
    "racimos terminales",
    "sicono",
    "tirso colgante (racimo de cimas)",
    "umbelas axilares",
    "umbelas de ciatios",
    "verticilastros",
}

DA_SIMETRIA_FLORAL = {
    "actinomorfa",
    "zigomorfa",
    "ligeramente zigomorfa",
    "actinomorfa y zigomorfa",
    "NA",
    "DD",
}

DA_PERIANTO = {"desarrollado", "reducido", "NA", "DD"}

DA_SEXUALIDAD_FLORAL = {
    "perfectas",
    "unisexuales",
    "unisexuales y perfectas (andromonoecia)",
    "unisexuales y perfectas (ginomonoecia)",
    "unisexuales y perfectas (poligamodioecia)",
    "unisexuales y perfectas (poligamomonoecia)",
    "NA",
    "DD",
}

DA_FRUTO = {
    "NA",
    "DD",
    "agregado de folículos",
    "antocarpo (aquenio)",
    "aquenio",
    "baya",
    "bellota",
    "cariópside",
    "cápsula",
    "cápsula alada",
    "cápsula doble",
    "drupa",
    "esquizocarpo",
    "folículo",
    "fruto agregado",
    "hesperidio",
    "par de folículos",
    "polidrupa agregada",
    "pomo",
    "sicono",
    "sámara",
    "sámara en infrutescencia leñosa",
    "vaina",
}

DA_DICCIONARIOS = {
    "supergrupo": DA_SUPERGRUPO,
    "ruderal": DA_BINARIO,
    "medicinal": DA_BINARIO,
    "tipo_hoja": DA_TIPO_HOJA,
    "subtipo_hoja": DA_SUBTIPO_HOJA,
    "persistencia_hoja": DA_PERSISTENCIA_HOJA,
    "forma_hoja": DA_FORMA_HOJA,
    "peciolo": DA_BINARIO_NA,
    "margen_hoja": DA_MARGEN_HOJA,
    "sistema_sexual": DA_SISTEMA_SEXUAL,
    "inflorescencia": DA_INFLORESCENCIA,
    "simetria_floral": DA_SIMETRIA_FLORAL,
    "perianto": DA_PERIANTO,
    "sexualidad_floral": DA_SEXUALIDAD_FLORAL,
    "fruto": DA_FRUTO,
    "espinas": DA_BINARIO,
    "latex": DA_BINARIO,
}

REGEX_RANGO_CORCHETES = re.compile(
    r"^(NA|DD|\d+(?:\.\d+)?|\[\d+(?:\.\d+)?-\d+(?:\.\d+)?\])$"
)
REGEX_FOLIOLOS_PRIM = re.compile(
    r"^(NA|DD|\d+|\[\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)?\](?:\s+pares?)?)$"
)

REGEX_TAG_ESCAPADO = re.compile(
    r"<(i|b|em|strong|sub|sup|br|span)\b[^>]*>|<(/?)(i|b|em|strong|sub|sup|br)>",
    re.IGNORECASE,
)


def extraer_texto_completo(elem):
    """Extrae el texto plano completo de un nodo XML incluyendo subelementos."""
    if elem is None:
        return ""
    return "".join(elem.itertext())


def extraer_xml_crudo_interno(elem):
    """Obtiene la serialización interna para detectar espacios iniciales/finales o saltos."""
    if elem is None:
        return ""
    parts = [elem.text or ""]
    for child in elem:
        parts.append(etree.tostring(child, encoding="unicode"))
    return "".join(parts)


def validar_cus(valor):
    """
    Valida el contenido de <presencia_en_cus_metropolitanos>.
    Retorna (es_valido, lista_errores).
    """
    errores = []
    val = valor.strip()
    if not val:
        return False, ["El campo <presencia_en_cus_metropolitanos> está vacío."]

    if val == "todos":
        return True, []

    if val.lower() == "todos" and val != "todos":
        errores.append(f"Capitalización incorrecta: '{val}' debe ser 'todos'.")
        return False, errores

    if val.startswith("todos excepto "):
        resto = val[len("todos excepto "):].strip()
        tokens = [t.strip() for t in re.split(r",|\sy\s", resto) if t.strip()]
        if not tokens:
            errores.append(f"Formato incompleto tras 'todos excepto': '{val}'.")
        for tok in tokens:
            if tok not in CUS_VALIDOS:
                errores.append(f"CU no reconocido en exclusión: '{tok}' (valor completo: '{val}').")
        return len(errores) == 0, errores

    # Lista separada por comas
    tokens = [t.strip() for t in val.split(",")]
    for tok in tokens:
        if tok not in CUS_VALIDOS:
            sugerencia = " (posible errata de 'CUTonala')" if tok == "GUTonala" else ""
            errores.append(f"CU inválido o mal escrito: '{tok}'{sugerencia}.")
    return len(errores) == 0, errores


def validar_longitud_apartados(ficha, advertencias, factor_tolerancia=1.0):
    """
    Revisa la longitud del texto plano en los apartados de la ficha frente a
    LIMITES_LONGITUD. Los excesos se registran como errores no bloqueantes
    (advertencias) para prevenir desbordamientos en el HTML compilado.
    """
    conteo_img = 0
    conteo_ref = 0

    for elem in ficha.iter():
        tag = elem.tag
        if tag not in LIMITES_LONGITUD:
            continue

        txt = re.sub(r"\s+", " ", extraer_texto_completo(elem)).strip()
        longitud = len(txt)
        limite = int(round(LIMITES_LONGITUD[tag] * factor_tolerancia))

        if longitud > limite:
            etiqueta_extra = ""
            if tag == "pie_de_foto":
                conteo_img += 1
                etiqueta_extra = f" (imagen #{conteo_img})"
            elif tag == "referencia":
                conteo_ref += 1
                etiqueta_extra = f" (referencia #{conteo_ref})"

            muestra = f"{txt[:70]}..." if len(txt) > 70 else txt
            advertencias.append((
                "Longitud de texto",
                f"El apartado <{tag}>{etiqueta_extra} tiene {longitud} caracteres "
                f"(máximo recomendado: {limite}): `{muestra}`",
            ))


def validar_datos_adicionales(ficha, advertencias):
    """
    Audita el bloque <datos_adicionales> contra los diccionarios controlados,
    universo de valores posibles, formatos de rango [min-max] y coherencia
    básica (NA/DD). Todos los hallazgos se registran como avisos no bloqueantes.
    """
    da = ficha.find("datos_adicionales")
    if da is None:
        advertencias.append((
            "Datos adicionales — Estructura",
            "Falta el bloque <datos_adicionales> al final de la ficha.",
        ))
        return

    valores = {}
    tags_encontrados = []
    for child in da:
        tags_encontrados.append(child.tag)
        valores[child.tag] = re.sub(r"\s+", " ", extraer_texto_completo(child)).strip()

    # 1. Estructura y orden de etiquetas
    faltantes = [t for t in ORDEN_DATOS_ADICIONALES if t not in valores]
    if faltantes:
        advertencias.append((
            "Datos adicionales — Estructura",
            f"Faltan etiquetas en <datos_adicionales>: {', '.join(f'<{t}>' for t in faltantes)}.",
        ))

    desconocidas = [t for t in tags_encontrados if t not in ORDEN_DATOS_ADICIONALES]
    if desconocidas:
        advertencias.append((
            "Datos adicionales — Estructura",
            f"Etiquetas no reconocidas en <datos_adicionales>: {', '.join(f'<{t}>' for t in desconocidas)}.",
        ))

    # 2. Validación contra diccionarios / universo de valores posibles
    for campo, diccionario in DA_DICCIONARIOS.items():
        if campo not in valores:
            continue
        val = valores[campo]
        if not val:
            advertencias.append((
                "Datos adicionales — Normalización",
                f"El campo <{campo}> está vacío (debe contener un valor válido, 'NA' o 'DD').",
            ))
        elif val not in diccionario:
            advertencias.append((
                "Datos adicionales — Normalización",
                f"Valor fuera de diccionario/universo esperado en <{campo}>: '{val}'.",
            ))

    # 3. Validación de rangos y formatos numéricos en corchetes
    if "foliolos_prim_numero" in valores:
        v_fol = valores["foliolos_prim_numero"]
        if not REGEX_FOLIOLOS_PRIM.match(v_fol):
            advertencias.append((
                "Datos adicionales — Normalización",
                f"Formato no normalizado en <foliolos_prim_numero>: '{v_fol}' "
                "(esperado: entero, '[min-max]', '[min-max] pares', 'NA' o 'DD').",
            ))

    for campo_rango in ("largo_hoja", "largo_foliolo", "largo_estrobilos_fem"):
        if campo_rango not in valores:
            continue
        v_rng = valores[campo_rango]
        if "hasta" in v_rng.lower() or not REGEX_RANGO_CORCHETES.match(v_rng):
            advertencias.append((
                "Datos adicionales — Normalización",
                f"Formato no normalizado en <{campo_rango}>: '{v_rng}' "
                "(esperado: '[min-max]', número, 'NA' o 'DD'; sin expresiones 'hasta').",
            ))

    # 4. Reglas de coherencia NA / aplicabilidad biológica
    tipo_hoja = valores.get("tipo_hoja", "")
    if tipo_hoja == "simple":
        for c_comp in ("foliolos_prim_numero", "largo_foliolo"):
            val_c = valores.get(c_comp, "")
            if val_c and val_c not in ("NA", "DD"):
                advertencias.append((
                    "Datos adicionales — Coherencia NA",
                    f"Con <tipo_hoja>simple</tipo_hoja>, <{c_comp}> debe ser 'NA' o 'DD' (encontrado: '{val_c}').",
                ))

    supergrupo = valores.get("supergrupo", "")
    if supergrupo == "Gimnospermas":
        for c_angio in ("inflorescencia", "simetria_floral", "perianto", "sexualidad_floral", "fruto"):
            val_a = valores.get(c_angio, "")
            if val_a and val_a not in ("NA", "DD"):
                advertencias.append((
                    "Datos adicionales — Coherencia NA",
                    f"En Gimnospermas, <{c_angio}> debe ser 'NA' o 'DD' (encontrado: '{val_a}').",
                ))
        val_est = valores.get("largo_estrobilos_fem", "")
        if val_est == "NA":
            advertencias.append((
                "Datos adicionales — Coherencia NA",
                "En Gimnospermas, <largo_estrobilos_fem> aplica y no debe ser 'NA' (usar rango o 'DD').",
            ))
    elif supergrupo and supergrupo != "DD":
        val_est = valores.get("largo_estrobilos_fem", "")
        if val_est and val_est not in ("NA", "DD"):
            advertencias.append((
                "Datos adicionales — Coherencia NA",
                f"En plantas con flor ({supergrupo}), <largo_estrobilos_fem> debe ser 'NA' (encontrado: '{val_est}').",
            ))


def validar_xml_fichas(xml_path, xsd_path=None, carpeta_imagenes_base=None, factor_tolerancia=1.0):
    """
    Ejecuta validación XSD, reglas de negocio/diccionarios controlados,
    revisión de longitud máxima de textos y auditoría no bloqueante de
    <datos_adicionales>. Retorna un diccionario con los resultados estructurados.
    """
    resultados = {
        "archivo_xml": xml_path,
        "archivo_xsd": xsd_path,
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "xml_bien_formado": False,
        "error_sintaxis_xml": None,
        "errores_xsd": [],
        "total_declarado": None,
        "total_real": 0,
        "hallazgos_globales": [],
        "fichas": [],
    }

    # 1. Parseo XML (Well-formedness)
    parser = etree.XMLParser(remove_blank_text=False)
    try:
        doc = etree.parse(xml_path, parser)
        resultados["xml_bien_formado"] = True
    except etree.XMLSyntaxError as e:
        resultados["error_sintaxis_xml"] = str(e)
        return resultados

    root = doc.getroot()
    total_decl = root.get("total_fichas")
    resultados["total_declarado"] = total_decl
    fichas_elems = root.findall("ficha")
    resultados["total_real"] = len(fichas_elems)

    if total_decl is not None and str(len(fichas_elems)) != str(total_decl):
        resultados["hallazgos_globales"].append({
            "severidad": "ERROR",
            "categoria": "Integridad Global",
            "mensaje": f"El atributo total_fichas='{total_decl}' no coincide con las {len(fichas_elems)} etiquetas <ficha> encontradas.",
        })

    # 2. Validación contra XSD (si se proporciona)
    if xsd_path and os.path.exists(xsd_path):
        try:
            xsd_doc = etree.parse(xsd_path)
            schema = etree.XMLSchema(xsd_doc)
            if not schema.validate(doc):
                for err in schema.error_log:
                    resultados["errores_xsd"].append({
                        "linea": err.line,
                        "columna": err.column,
                        "mensaje": err.message,
                    })
        except etree.XMLSchemaParseError as e:
            resultados["hallazgos_globales"].append({
                "severidad": "ERROR",
                "categoria": "Esquema XSD",
                "mensaje": f"Error al compilar el XSD: {e}",
            })

    # 3. Validación detallada por ficha
    for idx, ficha in enumerate(fichas_elems, start=1):
        archivo_attr = ficha.get("archivo", f"(sin atributo archivo #{idx})")
        errores = []
        advertencias = []

        # --- Metadatos ---
        meta = ficha.find("metadata_archivo")
        nombre_archivo = extraer_texto_completo(meta.find("nombre_archivo")).strip() if meta is not None else ""
        titulo_doc = extraer_texto_completo(meta.find("titulo_documento")).strip() if meta is not None else ""

        if archivo_attr != nombre_archivo:
            errores.append(("Metadatos", f"El atributo archivo='{archivo_attr}' difiere de <nombre_archivo>'{nombre_archivo}'</nombre_archivo>."))

        if " " in archivo_attr:
            errores.append(("Nombre de archivo", f"El nombre de archivo '{archivo_attr}' contiene espacios en blanco."))

        if not archivo_attr.endswith(".html"):
            errores.append(("Nombre de archivo", f"El archivo '{archivo_attr}' no tiene extensión '.html'."))

        # --- Taxonomía ---
        tax = ficha.find("taxonomia")
        nom_cient = extraer_texto_completo(tax.find("nombre_cientifico")).strip() if tax is not None else ""

        if not nom_cient:
            errores.append(("Taxonomía", "Falta <nombre_cientifico> o está vacío."))
        else:
            esperado_html = nom_cient.replace("×", "").replace("  ", " ").strip().replace(" ", "_") + ".html"
            if archivo_attr != esperado_html and " " not in archivo_attr:
                advertencias.append(("Coherencia archivo/especie", f"El archivo '{archivo_attr}' no coincide exactamente con el nombre científico '{nom_cient}' (esperado: '{esperado_html}')."))

            if "×" in nom_cient and "×" not in titulo_doc:
                advertencias.append(("Híbridos", f"<nombre_cientifico> incluye '×' ('{nom_cient}') pero <titulo_documento> lo omite ('{titulo_doc}')."))

        # --- Etiquetas superiores ---
        etq_sup = ficha.find("etiquetas_superiores")
        if etq_sup is not None:
            frec = extraer_texto_completo(etq_sup.find("frecuencia_abundancia")).strip()
            if frec not in FRECUENCIA_PERMITIDA:
                errores.append(("Diccionario <frecuencia_abundancia>", f"Valor fuera de diccionario: '{frec}'. Permitidos: {sorted(FRECUENCIA_PERMITIDA)}."))
            tipo_hojas = extraer_texto_completo(etq_sup.find("tipo_hojas")).strip()
            if not tipo_hojas:
                errores.append(("Etiquetas superiores", "<tipo_hojas> está vacío."))
        else:
            errores.append(("Estructura", "Falta el bloque <etiquetas_superiores>."))

        # --- Datos y características ---
        datos = ficha.find("datos_caracteristicas")
        if datos is not None:
            tags_presentes = [child.tag for child in datos]

            # Tags divergentes
            for tag in tags_presentes:
                if tag in TAGS_DIVERGENTES:
                    errores.append(("Tag divergente", f"Se encontró <{tag}>; debe normalizarse a <{TAGS_DIVERGENTES[tag]}>."))

            # Etiqueta original de otros_nombres_comunes
            onc = datos.find("otros_nombres_comunes")
            if onc is not None:
                etq_orig = onc.get("etiqueta_original", "")
                if etq_orig != "Otros nombres comunes":
                    advertencias.append(("Atributo etiqueta_original", f"En <otros_nombres_comunes>, etiqueta_original='{etq_orig}' (se recomienda uniformar a 'Otros nombres comunes')."))

            # Lista Roja UICN
            uicn_node = datos.find("lista_roja_uicn")
            if uicn_node is None:
                uicn_node = datos.find("estatus_en_la_lista_roja_uicn")
            if uicn_node is not None:
                uicn_val = extraer_texto_completo(uicn_node).strip()
                if uicn_val not in UICN_PERMITIDOS:
                    errores.append(("Diccionario <lista_roja_uicn>", f"Valor no permitido: '{uicn_val}'. Debe corresponder a la lista cerrada UICN (ej. 'LC (preocupación menor)', 'NE (no evaluado)')."))
            else:
                errores.append(("Estructura", "Falta el campo <lista_roja_uicn>."))

            # NOM-059
            nom059_node = datos.find("nom_059_semarnat_2010")
            if nom059_node is not None:
                nom059_val = extraer_texto_completo(nom059_node).strip()
                if nom059_val not in NOM059_PERMITIDOS:
                    errores.append(("Diccionario <nom_059_semarnat_2010>", f"Valor no permitido o con errata: '{nom059_val}'."))

            # Presencia en CUs
            cus_node = datos.find("presencia_en_cus_metropolitanos")
            if cus_node is not None:
                cus_val = extraer_texto_completo(cus_node).strip()
                ok_cus, errs_cus = validar_cus(cus_val)
                if not ok_cus:
                    for ec in errs_cus:
                        errores.append(("Diccionario <presencia_en_cus_metropolitanos>", ec))
            else:
                errores.append(("Estructura", "Falta el campo <presencia_en_cus_metropolitanos>."))

            # Sinónimos: revisar saltos de línea / espacios iniciales
            sin_node = datos.find("sinonimos")
            if sin_node is not None:
                raw_sin = extraer_xml_crudo_interno(sin_node)
                if raw_sin.startswith("\n") or raw_sin.startswith("  "):
                    advertencias.append(("Formato interno <sinonimos>", "Contiene salto de línea o sangría inicial antes del contenido."))

            # Fenología: verificar par completo
            tiene_angio = ("floracion" in tags_presentes or "fructificacion" in tags_presentes)
            tiene_gimno = ("polinizacion" in tags_presentes or "dispersion_de_semillas" in tags_presentes)
            if tiene_angio and tiene_gimno:
                errores.append(("Fenología", "Mezcla etiquetas de angiospermas y gimnospermas."))
            elif tiene_angio and not ("floracion" in tags_presentes and "fructificacion" in tags_presentes):
                errores.append(("Fenología", "Falta <floracion> o <fructificacion>."))
            elif tiene_gimno and not ("polinizacion" in tags_presentes and "dispersion_de_semillas" in tags_presentes):
                errores.append(("Fenología", "Falta <polinizacion> o <dispersion_de_semillas>."))
            elif not tiene_angio and not tiene_gimno:
                errores.append(("Fenología", "Faltan los campos fenológicos."))

        # --- Imágenes ---
        imgs = ficha.find("imagenes")
        if imgs is not None:
            lista_imgs = imgs.findall("imagen")
            if not lista_imgs:
                errores.append(("Imágenes", "El bloque <imagenes> está vacío."))
            for i_img, img_node in enumerate(lista_imgs, start=1):
                ruta_txt = extraer_texto_completo(img_node.find("ruta")).strip()
                if not ruta_txt:
                    errores.append(("Imágenes", f"Imagen #{i_img} sin <ruta>."))
                    continue
                if not ruta_txt.endswith(".jpg"):
                    advertencias.append(("Rutas de imágenes", f"Extensión distinta de '.jpg' en '{ruta_txt}'."))
                if "/" in ruta_txt:
                    carpeta_img, nombre_img = ruta_txt.split("/", 1)
                    esperado_carpeta = archivo_attr.replace(".html", "")
                    if carpeta_img != esperado_carpeta:
                        advertencias.append(("Coherencia carpeta/archivo", f"La carpeta de imagen '{carpeta_img}/' difiere del nombre de archivo '{archivo_attr}'."))
                    if "_" in nombre_img:
                        partes = nombre_img.split("_", 1)
                        if partes[1] and partes[1][0].islower():
                            advertencias.append(("Nomenclatura de imagen", f"Nombre tras prefijo en minúscula en '{ruta_txt}'."))
                if carpeta_imagenes_base:
                    ruta_fisica = os.path.join(carpeta_imagenes_base, ruta_txt)
                    if not os.path.exists(ruta_fisica):
                        errores.append(("Archivo faltante", f"No se encontró la imagen en disco: '{ruta_fisica}'."))

        # --- Referencias y etiquetas HTML escapadas ---
        refs = ficha.find("referencias")
        if refs is not None:
            for r_idx, ref in enumerate(refs.findall("referencia"), start=1):
                txt_ref = extraer_texto_completo(ref)
                if REGEX_TAG_ESCAPADO.search(txt_ref):
                    errores.append(("Marcado escapado en <referencia>", f"La referencia #{r_idx} contiene etiquetas HTML literales/escapadas (ej. <i>) en texto plano: `{txt_ref[:80]}...`"))
                if "\n" in txt_ref.strip():
                    advertencias.append(("Formato interno <referencia>", f"La referencia #{r_idx} contiene saltos de línea internos."))
        else:
            errores.append(("Estructura", "Falta el bloque <referencias>."))

        # Detección de tags escapados en cualquier otro campo
        for elem in ficha.iter():
            if elem.tag != "referencia" and elem.text and REGEX_TAG_ESCAPADO.search(elem.text):
                errores.append(("Marcado escapado", f"El nodo <{elem.tag}> contiene etiquetas HTML sin parsear: `{elem.text[:60]}...`"))

        # --- Validación de longitud de textos por apartado (no bloqueante) ---
        validar_longitud_apartados(ficha, advertencias, factor_tolerancia=factor_tolerancia)

        # --- Validación de <datos_adicionales> (no bloqueante) ---
        validar_datos_adicionales(ficha, advertencias)

        resultados["fichas"].append({
            "archivo": archivo_attr,
            "nombre_cientifico": nom_cient,
            "errores": errores,
            "advertencias": advertencias,
        })

    return resultados


def generar_reporte_md(resultados, md_output_path):
    """Genera el reporte completo de validación automática en formato Markdown."""
    total_fichas = resultados["total_real"]
    fichas_con_errores = [f for f in resultados["fichas"] if f["errores"]]
    fichas_solo_adv = [f for f in resultados["fichas"] if not f["errores"] and f["advertencias"]]
    fichas_limpias = [f for f in resultados["fichas"] if not f["errores"] and not f["advertencias"]]
    fichas_texto_largo = [
        f for f in resultados["fichas"]
        if any(cat == "Longitud de texto" for cat, _ in f["advertencias"])
    ]
    fichas_datos_adic_adv = [
        f for f in resultados["fichas"]
        if any(cat.startswith("Datos adicionales") for cat, _ in f["advertencias"])
    ]

    conteo_cat_err = Counter()
    conteo_cat_adv = Counter()
    for f in resultados["fichas"]:
        for cat, _ in f["errores"]:
            conteo_cat_err[cat] += 1
        for cat, _ in f["advertencias"]:
            conteo_cat_adv[cat] += 1

    xsd_estado = (
        "Aprobado (0 errores)"
        if not resultados["errores_xsd"] and resultados["xml_bien_formado"]
        else f"{len(resultados['errores_xsd'])} errores XSD detectados"
    )

    lines = [
        "# Reporte Automático de Validación XML de Fichas de Árboles",
        "",
        f"Este reporte presenta los resultados de la auditoría técnica previa a la compilación HTML sobre el archivo `{os.path.basename(resultados['archivo_xml'])}`, ejecutada el **{resultados['fecha']}**.",
        "",
        "## 1. Resumen Ejecutivo de Validación",
        "",
        "Los siguientes indicadores resumen el estado general del archivo XML frente al esquema XSD, los diccionarios controlados, los límites de longitud de texto y la normalización no bloqueante de `<datos_adicionales>`.",
        "",
        "| Indicador | Resultado |",
        "| :--- | :--- |",
        f"| Sintaxis XML (Well-formedness) | {'Válido' if resultados['xml_bien_formado'] else 'ERROR CRÍTICO'} |",
        f"| Validación contra esquema XSD | {xsd_estado} |",
        f"| Total de fichas declaradas (`total_fichas`) | {resultados['total_declarado']} |",
        f"| Total de fichas procesadas (`<ficha>`) | {total_fichas} |",
        f"| Fichas con errores bloqueantes | {len(fichas_con_errores)} |",
        f"| Fichas con advertencias / errores no bloqueantes | {len(fichas_solo_adv)} |",
        f"| Fichas con apartados de texto largo (no bloqueante) | {len(fichas_texto_largo)} |",
        f"| Fichas con avisos en `<datos_adicionales>` (no bloqueante) | {len(fichas_datos_adic_adv)} |",
        f"| Fichas sin observaciones | {len(fichas_limpias)} |",
        "",
    ]

    if not resultados["xml_bien_formado"]:
        lines.extend([
            "## Error Crítico de Sintaxis XML",
            "",
            f"No fue posible analizar el archivo XML debido a un error de sintaxis: `{resultados['error_sintaxis_xml']}`.",
            "",
        ])
    else:
        if resultados["hallazgos_globales"]:
            lines.extend(["## 2. Hallazgos Globales", ""])
            for h in resultados["hallazgos_globales"]:
                lines.append(f"- **[{h['severidad']}] {h['categoria']}**: {h['mensaje']}")
            lines.append("")

        lines.extend([
            "## 2. Distribución de Hallazgos por Categoría",
            "",
            "La agrupación por categoría distingue entre errores bloqueantes (que impiden compilar HTML correctamente) y errores no bloqueantes o advertencias (incluidos los excesos de longitud de texto y avisos de normalización en `<datos_adicionales>`).",
            "",
            "| Categoría | Severidad | Ocurrencias |",
            "| :--- | :--- | :---: |",
        ])
        for cat, cnt in conteo_cat_err.most_common():
            lines.append(f"| {cat} | Error bloqueante | {cnt} |")
        for cat, cnt in conteo_cat_adv.most_common():
            lines.append(f"| {cat} | Error no bloqueante (Advertencia) | {cnt} |")
        if not conteo_cat_err and not conteo_cat_adv:
            lines.append("| Ninguna | N/A | 0 |")
        lines.append("")

        if resultados["errores_xsd"]:
            lines.extend([
                "## 3. Errores de Validación contra Esquema XSD",
                "",
                "El analizador XSD detectó las siguientes violaciones estructurales o de tipos restringidos:",
                "",
                "| Línea | Columna | Descripción del error XSD |",
                "| :--- | :--- | :--- |",
            ])
            for ex in resultados["errores_xsd"][:100]:
                msg_limpio = ex["mensaje"].replace("|", "\\|")
                lines.append(f"| {ex['linea']} | {ex['columna']} | {msg_limpio} |")
            if len(resultados["errores_xsd"]) > 100:
                lines.append(f"| ... | ... | Se omitieron {len(resultados['errores_xsd']) - 100} errores adicionales. |")
            lines.append("")

        lines.extend([
            "## 4. Detalle de Fichas con Errores Bloqueantes",
            "",
            "Las fichas listadas a continuación incumplen diccionarios controlados, contienen etiquetas divergentes o presentan errores de marcado/nomenclatura que deben corregirse antes de compilar a HTML.",
            "",
        ])
        if fichas_con_errores:
            for f in fichas_con_errores:
                lines.append(f"### `{f['archivo']}` (*{f['nombre_cientifico']}*)")
                lines.append("")
                for cat, msg in f["errores"]:
                    lines.append(f"- **Error — {cat}**: {msg}")
                for cat, msg in f["advertencias"]:
                    lines.append(f"- **No bloqueante — {cat}**: {msg}")
                lines.append("")
        else:
            lines.append("No se detectaron errores bloqueantes en ninguna ficha.")
            lines.append("")

        if fichas_solo_adv:
            lines.extend([
                "## 5. Fichas con Errores No Bloqueantes y Advertencias",
                "",
                "Estas fichas son estructuralmente válidas y aptas para compilación, pero presentan discrepancias menores de estilo, longitudes de texto elevadas o avisos de normalización en `<datos_adicionales>`.",
                "",
            ])
            for f in fichas_solo_adv:
                lines.append(f"### `{f['archivo']}` (*{f['nombre_cientifico']}*)")
                lines.append("")
                for cat, msg in f["advertencias"]:
                    lines.append(f"- **No bloqueante — {cat}**: {msg}")
                lines.append("")

        lines.extend([
            "## 6. Veredicto de Compilación",
            "",
            f"- Estado recomendado: **{'APROBADO PARA COMPILACIÓN HTML' if len(fichas_con_errores) == 0 and not resultados['errores_xsd'] else 'REQUIERE CORRECCIÓN PREVIA A LA COMPILACIÓN HTML'}**.",
            "",
        ])

    with open(md_output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Reporte de validación generado en: {md_output_path}")


if __name__ == "__main__":
    arg_parser = argparse.ArgumentParser(description="Validador automático de fichas XML de árboles.")
    arg_parser.add_argument("xml", nargs="?", default="fichas_arboles.xml", help="Ruta al archivo XML de fichas.")
    arg_parser.add_argument("--xsd", default="fichas_arboles.xsd", help="Ruta al esquema XSD.")
    arg_parser.add_argument("--out", default="reporte_validacion_xml.md", help="Ruta del reporte Markdown de salida.")
    arg_parser.add_argument("--img-dir", default=None, help="Carpeta base de imágenes para verificar existencia en disco (opcional).")
    arg_parser.add_argument("--factor-longitud", type=float, default=1.0, help="Multiplicador opcional para ajustar los límites máximos de texto (por defecto: 1.0).")
    args = arg_parser.parse_args()

    res = validar_xml_fichas(
        args.xml,
        xsd_path=args.xsd,
        carpeta_imagenes_base=args.img_dir,
        factor_tolerancia=args.factor_longitud,
    )
    generar_reporte_md(res, args.out)
