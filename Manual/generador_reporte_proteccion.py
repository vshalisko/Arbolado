import argparse
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime

# Conectores y marcadores botánicos que deben permanecer en letra normal (sin cursiva)
MARCADORES_NORMALES = {
    '×', 'x',
    'subsp.', 'ssp.', 'var.', 'subvar.', 'f.', 'fo.', 'forma',
    'nothosubsp.', 'nothovar.', 'cv.', 'agg.', 's.l.', 's.s.'
}

# Categorías UICN consideradas de amenaza o preocupación (distintas de LC, DD y NE)
UICN_PROTECCION = {'EX', 'EW', 'CR', 'EN', 'VU', 'NT'}


def texto_limpio(elem):
    """Extrae todo el texto de un elemento XML normalizando espacios."""
    if elem is None:
        return ""
    return re.sub(r'\s+', ' ', "".join(elem.itertext())).strip()


def texto_con_formato_interno_a_md(elem):
    """
    Si el elemento XML contiene subetiquetas <i>, las convierte directamente
    a formato Markdown (*texto*) manteniendo el resto en letra normal.
    """
    partes = []
    if elem.text:
        partes.append(elem.text)
    for hijo in elem:
        contenido_hijo = "".join(hijo.itertext()).strip()
        if hijo.tag == 'i' and contenido_hijo:
            partes.append(f"*{contenido_hijo}*")
        elif contenido_hijo:
            partes.append(contenido_hijo)
        if hijo.tail:
            partes.append(hijo.tail)
    resultado = "".join(partes)
    return re.sub(r'\s+', ' ', resultado).strip()


def formatear_nombre_cientifico_md(elem_nombre):
    """
    Formatea el <nombre_cientifico> en Markdown:
    - Especies regulares: *Género especie*
    - Híbridos: *Género* × *especie*
    - Taxones subespecíficos: *Género especie* subsp. *subespecie* (o var., f., etc.)
    """
    if elem_nombre is None:
        return ""

    if len(elem_nombre) > 0:
        return texto_con_formato_interno_a_md(elem_nombre)

    nombre_plano = re.sub(r'\s+', ' ', (elem_nombre.text or "")).strip()
    if not nombre_plano:
        return ""

    tokens = nombre_plano.split(' ')
    resultado = []
    buffer_cursiva = []

    def vaciar_buffer():
        if buffer_cursiva:
            resultado.append(f"*{' '.join(buffer_cursiva)}*")
            buffer_cursiva.clear()

    for token in tokens:
        if token in MARCADORES_NORMALES or token.lower() in MARCADORES_NORMALES:
            vaciar_buffer()
            resultado.append(token)
        elif token.startswith("'") and token.endswith("'"):
            vaciar_buffer()
            resultado.append(token)
        else:
            buffer_cursiva.append(token)

    vaciar_buffer()
    return " ".join(resultado)


def clave_orden_alfabetico(nombre_cientifico_plano):
    """Clave normalizada para ordenar alfabéticamente ignorando '×' y acentos."""
    limpio = re.sub(r'[×]', '', nombre_cientifico_plano)
    limpio = re.sub(r'\s+', ' ', limpio).strip().lower()
    normalizado = unicodedata.normalize('NFKD', limpio)
    return ''.join(c for c in normalizado if not unicodedata.combining(c))


def extraer_codigo_uicn(valor_uicn):
    """
    Normaliza el valor del campo Lista Roja UICN y devuelve (codigo, texto_original).
    Ejemplos:
      'LC (preocupación menor)' -> 'LC'
      'EN (amenazada)' -> 'EN'
      'no evaluada' -> 'NE'
      'Datos deficientes' -> 'DD'
    """
    if not valor_uicn:
        return "", ""
    texto = valor_uicn.strip()
    lower = texto.lower()

    m = re.match(r'^(EX|EW|CR|EN|VU|NT|LC|DD|NE)\b', texto, re.IGNORECASE)
    if m:
        return m.group(1).upper(), texto

    if 'no evaluad' in lower:
        return 'NE', texto
    if 'datos insuficientes' in lower or 'datos deficientes' in lower:
        return 'DD', texto
    if 'preocupación menor' in lower or 'preocupacion menor' in lower:
        return 'LC', texto
    if 'casi amenazada' in lower:
        return 'NT', texto
    if 'vulnerable' in lower:
        return 'VU', texto
    if 'peligro crítico' in lower or 'peligro critico' in lower:
        return 'CR', texto
    if 'en peligro' in lower:
        return 'EN', texto

    return 'OTRO', texto


def dividir_oraciones(texto):
    """Divide un párrafo en oraciones respetando abreviaturas botánicas (subsp., var., etc.)."""
    if not texto:
        return []
    protegido = texto.strip()
    abrevs = ['subsp.', 'ssp.', 'var.', 'subvar.', 'f.', 'fo.', 'sp.', 'spp.', 'et al.', 'cf.', 'aff.', 'ca.']
    for idx, ab in enumerate(abrevs):
        protegido = re.sub(r'\b' + re.escape(ab), f"__ABREV{idx}__", protegido, flags=re.IGNORECASE)
    oraciones = re.split(r'(?<=[.!?])\s+', protegido)
    resultado = []
    for o in oraciones:
        for idx, ab in enumerate(abrevs):
            o = o.replace(f"__ABREV{idx}__", ab)
        o = o.strip()
        if o:
            resultado.append(o)
    return resultado


def extraer_estatus_nom(datos_elem, notas_md):
    """
    Extrae el estatus NOM-059-SEMARNAT-2010 desde el tag dedicado o desde <notas>.
    Retorna (estatus_nom, fuente_nom, oracion_nota).
    """
    if datos_elem is not None:
        nom_elem = datos_elem.find('nom_059_semarnat_2010')
        if nom_elem is not None:
            val = texto_limpio(nom_elem)
            if val:
                return val, "campo", ""

    # Buscar mención en <notas> (ej. Acer binzayedii)
    for oracion in dividir_oraciones(notas_md):
        if re.search(r'NOM-?059', oracion, re.IGNORECASE):
            m = re.search(
                r'estatus\s+([A-Z]{1,2}\s*\([^)]+\)(?:\s*(?:no\s+)?endémica)?)',
                oracion,
                re.IGNORECASE
            )
            if m:
                return f"{m.group(1).strip()} (en notas)", "notas", oracion
            return "Mencionada en notas", "notas", oracion

    return "", "", ""


def extraer_estatus_cites(ficha_elem, datos_elem, notas_md):
    """
    Extrae la inclusión en CITES desde un posible tag <cites> o desde <notas>,
    conservando cualquier anotación adicional (ej. ejemplares silvestres, maderables).
    Retorna (estatus_cites, oracion_nota).
    """
    for contenedor in (ficha_elem, datos_elem):
        if contenedor is not None:
            cites_elem = contenedor.find('cites')
            if cites_elem is not None:
                val = texto_limpio(cites_elem)
                if val:
                    return val, ""

    for oracion in dividir_oraciones(notas_md):
        if re.search(r'\bCITES\b', oracion, re.IGNORECASE):
            m_ap = re.search(r'ap[eé]ndice\s+(I{1,3})\b', oracion, re.IGNORECASE)
            apendice = f"Apéndice {m_ap.group(1).upper()}" if m_ap else "Incluida"

            # Detectar anotaciones relevantes entre paréntesis o cláusulas explicativas
            m_paren = re.search(r'\(([^)]+)\)', oracion)
            m_bajo = re.search(r'(bajo\s+la\s+anotaci[oó]n[^.]+)', oracion, re.IGNORECASE)
            if m_paren:
                resumen = f"{apendice} ({m_paren.group(1).strip()})"
            elif m_bajo:
                resumen = f"{apendice} ({m_bajo.group(1).strip()})"
            else:
                resumen = apendice
            return resumen, oracion

    return "", ""


def extraer_anotacion_adicional_cites(oracion):
    """
    Verifica si la oración de CITES contiene información adicional más allá de
    la mención estándar ('Especie incluida en [el] apéndice [I/II/III] de CITES').
    Si solo es la mención estándar, devuelve cadena vacía.
    """
    if not oracion:
        return ""
    patron_estandar = r'^\s*(?:(?:la\s+)?especie\s+)?incluid[ao]\s+en\s+(?:el\s+)?ap[eé]ndice\s+I{1,3}\s+de\s+CITES\s*\.?\s*$'
    if re.match(patron_estandar, oracion, re.IGNORECASE):
        return ""
    return oracion


def limpiar_familia(familia_txt):
    """Elimina subfamilias entre paréntesis para agrupar/mostrar la familia limpia."""
    if not familia_txt:
        return ""
    limpia = re.sub(r'\s*\([^)]*\)', '', familia_txt).strip()
    if limpia.lower() == 'cyacadaceae':
        return 'Cycadaceae'
    return limpia


def procesar_fichas_proteccion(archivo_xml, incluir_ne=False):
    """Analiza todas las fichas del XML y extrae las especies con estatus de protección."""
    tree = ET.parse(archivo_xml)
    root = tree.getroot()

    total_fichas = 0
    protegidas = []
    no_evaluadas_sin_otro_estatus = []

    for ficha in root.findall('ficha'):
        total_fichas += 1
        archivo = ficha.get('archivo', '')
        tax = ficha.find('taxonomia')
        datos = ficha.find('datos_caracteristicas')
        notas_elem = ficha.find('notas')

        if tax is None:
            continue

        elem_cientifico = tax.find('nombre_cientifico')
        nombre_cientifico_plano = texto_limpio(elem_cientifico)
        nombre_cientifico_md = formatear_nombre_cientifico_md(elem_cientifico)
        nombre_comun = texto_limpio(tax.find('nombre_comun'))

        familia = ""
        cus = ""
        uicn_raw = ""
        if datos is not None:
            familia = limpiar_familia(texto_limpio(datos.find('familia')))
            cus = texto_limpio(datos.find('presencia_en_cus_metropolitanos'))
            uicn_elem = datos.find('lista_roja_uicn')
            if uicn_elem is None:
                uicn_elem = datos.find('estatus_en_la_lista_roja_uicn')
            uicn_raw = texto_limpio(uicn_elem)

        notas_md = texto_con_formato_interno_a_md(notas_elem) if notas_elem is not None else ""
        uicn_code, uicn_texto = extraer_codigo_uicn(uicn_raw)
        nom_estatus, nom_fuente, nom_oracion = extraer_estatus_nom(datos, notas_md)
        cites_estatus, cites_oracion = extraer_estatus_cites(ficha, datos, notas_md)

        # Recopilar anotaciones relevantes de <notas>
        anotaciones = []
        if nom_oracion:
            anotaciones.append(nom_oracion)
        if cites_oracion and cites_oracion not in anotaciones:
            anotaciones.append(cites_oracion)

        # Determinar si entra en el criterio de protección
        uicn_distinto_lc_dd = bool(uicn_code) and uicn_code not in {'LC', 'DD'}
        es_uicn_proteccion = uicn_code in UICN_PROTECCION
        tiene_nom = bool(nom_estatus)
        tiene_cites = bool(cites_estatus)

        registro = {
            'archivo': archivo,
            'clave_orden': clave_orden_alfabetico(nombre_cientifico_plano),
            'cientifico_plano': nombre_cientifico_plano,
            'cientifico_md': nombre_cientifico_md,
            'comun': nombre_comun,
            'familia': familia,
            'cus': cus,
            'uicn_code': uicn_code,
            'uicn_texto': uicn_texto,
            'nom_estatus': nom_estatus,
            'nom_fuente': nom_fuente,
            'cites_estatus': cites_estatus,
            'cites_oracion': cites_oracion,
            'anotaciones': " ".join(anotaciones).strip(),
            'notas_completas': notas_md,
        }

        if es_uicn_proteccion or tiene_nom or tiene_cites or (incluir_ne and uicn_distinto_lc_dd):
            protegidas.append(registro)
        elif uicn_code == 'NE':
            no_evaluadas_sin_otro_estatus.append(registro)

    protegidas.sort(key=lambda x: x['clave_orden'])
    no_evaluadas_sin_otro_estatus.sort(key=lambda x: x['clave_orden'])

    return {
        'total_fichas': total_fichas,
        'protegidas': protegidas,
        'no_evaluadas': no_evaluadas_sin_otro_estatus,
    }


def escapar_celda_md(texto):
    """Evita rupturas en celdas de tablas Markdown."""
    if not texto:
        return "—"
    return texto.replace('|', '\\|').replace('\n', ' ').strip()


def generar_reporte_md(resultados, archivo_xml, archivo_md_salida, incluir_ne=False):
    """Genera el reporte completo en Markdown con tabla consolidada y desgloses."""
    total = resultados['total_fichas']
    protegidas = resultados['protegidas']
    no_evaluadas = resultados['no_evaluadas']

    cnt_uicn_amenaza = sum(1 for r in protegidas if r['uicn_code'] in UICN_PROTECCION)
    cnt_nom = sum(1 for r in protegidas if r['nom_estatus'])
    cnt_cites = sum(1 for r in protegidas if r['cites_estatus'])

    fecha_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    lineas = [
        "# Reporte de Especies con Estatus de Protección",
        "",
        f"Análisis generado a partir de `{archivo_xml}` el **{fecha_str}**.",
        "",
        "## 1. Resumen General",
        "",
        "Se evaluaron todas las fichas del catálogo considerando tres instrumentos de conservación: la **Lista Roja de la UICN** (categorías distintas de `LC` y `DD`), la norma mexicana **NOM-059-SEMARNAT-2010** (tanto en su etiqueta dedicada como en las anotaciones de `<notas>`) y los Apéndices de **CITES** (extraídos de `<notas>` incluyendo sus anotaciones específicas).",
        "",
        "| Indicador | Cantidad |",
        "| :--- | :---: |",
        f"| Total de fichas analizadas | {total} |",
        f"| Especies con estatus de protección reportado | {len(protegidas)} |",
        f"| Con categoría de amenaza/preocupación en UICN (`CR`, `EN`, `VU`, `NT`) | {cnt_uicn_amenaza} |",
        f"| Incluidas o referenciadas en NOM-059-SEMARNAT-2010 | {cnt_nom} |",
        f"| Incluidas en Apéndices de CITES | {cnt_cites} |",
        f"| Especies `NE` (No evaluadas en UICN) sin otro estatus de protección | {len(no_evaluadas)} |",
        "",
        "## 2. Tabla Consolidada de Especies con Estatus de Protección",
        "",
        "La siguiente tabla reúne en orden alfabético a todas las especies que cumplen al menos uno de los criterios de protección o regulación evaluados, mostrando sus valores de UICN, NOM-059, CITES, distribución en Centros Universitarios y las anotaciones contextuales extraídas de `<notas>`.",
        "",
        "| # | Especie | Familia | Lista Roja UICN | NOM-059-SEMARNAT-2010 | CITES | Presencia en CUs | Anotaciones relevantes |",
        "| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for idx, r in enumerate(protegidas, start=1):
        especie_col = f"{r['cientifico_md']} [{r['comun']}]" if r['comun'] else r['cientifico_md']
        lineas.append(
            f"| {idx} | {escapar_celda_md(especie_col)} | {escapar_celda_md(r['familia'])} | "
            f"{escapar_celda_md(r['uicn_texto'])} | {escapar_celda_md(r['nom_estatus'])} | "
            f"{escapar_celda_md(r['cites_estatus'])} | {escapar_celda_md(r['cus'])} | "
            f"{escapar_celda_md(r['anotaciones'])} |"
        )

    # Sección 3: Desglose por instrumento
    lineas.extend([
        "",
        "## 3. Desglose por Instrumento Normativo y Lista",
        "",
        "A continuación se agrupan las especies por cada lista o convenio para facilitar la verificación puntual de categorías y anotaciones.",
        "",
        "### 3.1. Lista Roja de la UICN (estatus distinto de `LC` y `DD`)",
        "",
        "Especies clasificadas en categorías de amenaza o preocupación (`CR`, `EN`, `VU`, `NT`, `EW`, `EX`):",
        ""
    ])

    orden_uicn = ['CR', 'EN', 'VU', 'NT', 'EW', 'EX']
    uicn_items = [r for r in protegidas if r['uicn_code'] in UICN_PROTECCION]
    uicn_items.sort(key=lambda x: (orden_uicn.index(x['uicn_code']) if x['uicn_code'] in orden_uicn else 99, x['clave_orden']))
    if uicn_items:
        for idx, r in enumerate(uicn_items, start=1):
            especie_str = f"{r['cientifico_md']} [{r['comun']}]" if r['comun'] else r['cientifico_md']
            lineas.append(f"{idx}. {especie_str} — **{r['uicn_texto']}**")
    else:
        lineas.append("No se encontraron especies en categorías `CR`, `EN`, `VU` o `NT`.")

    lineas.extend([
        "",
        "### 3.2. NOM-059-SEMARNAT-2010",
        "",
        "Especies registradas en `<nom_059_semarnat_2010>` o referenciadas explícitamente en `<notas>`:",
        ""
    ])

    nom_items = [r for r in protegidas if r['nom_estatus']]
    if nom_items:
        for idx, r in enumerate(nom_items, start=1):
            especie_str = f"{r['cientifico_md']} [{r['comun']}]" if r['comun'] else r['cientifico_md']
            extra = f" — *Nota:* {r['anotaciones']}" if r['nom_fuente'] == 'notas' and r['anotaciones'] else ""
            lineas.append(f"{idx}. {especie_str} — **{r['nom_estatus']}**{extra}")
    else:
        lineas.append("No se encontraron especies con registro en NOM-059-SEMARNAT-2010.")

    lineas.extend([
        "",
        "### 3.3. Apéndices de CITES",
        "",
        "Especies con mención a CITES en sus fichas, conservando las anotaciones adicionales cuando contienen información complementaria:",
        ""
    ])

    cites_items = [r for r in protegidas if r['cites_estatus']]
    if cites_items:
        for idx, r in enumerate(cites_items, start=1):
            especie_str = f"{r['cientifico_md']} [{r['comun']}]" if r['comun'] else r['cientifico_md']
            extra_cites = extraer_anotacion_adicional_cites(r['cites_oracion'])
            nota_txt = f" — *Anotación:* {extra_cites}" if extra_cites else ""
            lineas.append(f"{idx}. {especie_str} — **{r['cites_estatus']}**{nota_txt}")
    else:
        lineas.append("No se encontraron especies con mención a CITES.")

    if no_evaluadas and not incluir_ne:
        lineas.extend([
            "",
            "## 4. Especies No Evaluadas (`NE`) en la Lista Roja UICN (sin otro estatus)",
            "",
            "Aunque `NE` (No evaluada) es técnicamente distinto de `LC` y `DD`, no representa una categoría de riesgo ni protección activa. Las siguientes especies presentan `NE` en `<lista_roja_uicn>` y no registran estatus en NOM-059 ni CITES (pueden incluirse en la tabla principal ejecutando el script con `--incluir-ne`):",
            ""
        ])
        for idx, r in enumerate(no_evaluadas, start=1):
            especie_str = f"{r['cientifico_md']} [{r['comun']}]" if r['comun'] else r['cientifico_md']
            lineas.append(f"{idx}. {especie_str} — {r['uicn_texto']}")

    contenido = "\n".join(lineas) + "\n"
    with open(archivo_md_salida, 'w', encoding='utf-8') as f:
        f.write(contenido)

    print(f"Reporte generado exitosamente: {archivo_md_salida}")
    print(f"Fichas analizadas: {total} | Especies con estatus de protección: {len(protegidas)}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description="Genera un reporte Markdown de especies con estatus de protección (UICN ≠ LC/DD, NOM-059, CITES) desde Fichas_XML."
    )
    parser.add_argument(
        "xml_entrada",
        nargs="?",
        default="fichas_arboles.xml",
        help="Ruta al archivo XML de entrada (por defecto: fichas_arboles.xml)"
    )
    parser.add_argument(
        "-o", "--out",
        default="reporte_estatus_proteccion.md",
        help="Ruta del archivo Markdown de salida (por defecto: reporte_estatus_proteccion.md)"
    )
    parser.add_argument(
        "--incluir-ne",
        action="store_true",
        help="Incluye en la tabla principal las especies con estatus UICN 'NE' (No evaluada) que no tienen NOM-059 ni CITES."
    )
    args = parser.parse_args()

    resultados = procesar_fichas_proteccion(args.xml_entrada, incluir_ne=args.incluir_ne)
    generar_reporte_md(resultados, args.xml_entrada, args.out, incluir_ne=args.incluir_ne)
