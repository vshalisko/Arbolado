import argparse
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict

# Conectores y marcadores botánicos que deben permanecer en letra normal (sin cursiva)
MARCADORES_NORMALES = {
    '×', 'x',
    'subsp.', 'ssp.', 'var.', 'subvar.', 'f.', 'fo.', 'forma',
    'nothosubsp.', 'nothovar.', 'cv.', 'agg.', 's.l.', 's.s.'
}

# Orden taxonómico jerárquico estándar (APG IV / PPG I) para la lista por familias
ORDEN_TAXONES_SUPERIORES = [
    "Helechos",
    "Gimnospermas",
    "Monocotiledóneas",
    "Angiospermas basales",
    "Eudicotiledóneas basales",
    "Eudicotiledóneas rósidas",
    "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Eudicotiledóneas astéridas",
    "Otros taxones (sin clasificar)"
]

# Normalización de erratas conocidas en nombres de familia dentro del XML
NORMALIZACION_FAMILIAS = {
    "Cyacadaceae": "Cycadaceae",
}

# Mapeo de familias botánicas (APG IV / PPG I) a su taxón superior
FAMILIA_A_TAXON_SUPERIOR = {
    # Helechos (Polypodiopsida)
    "Aspleniaceae": "Helechos",
    "Blechnaceae": "Helechos",
    "Cyatheaceae": "Helechos",
    "Dicksoniaceae": "Helechos",
    "Nephrolepidaceae": "Helechos",
    "Polypodiaceae": "Helechos",
    "Pteridaceae": "Helechos",

    # Gimnospermas
    "Araucariaceae": "Gimnospermas",
    "Cupressaceae": "Gimnospermas",
    "Cycadaceae": "Gimnospermas",
    "Ephedraceae": "Gimnospermas",
    "Ginkgoaceae": "Gimnospermas",
    "Pinaceae": "Gimnospermas",
    "Podocarpaceae": "Gimnospermas",
    "Taxaceae": "Gimnospermas",
    "Zamiaceae": "Gimnospermas",

    # Monocotiledóneas
    "Agavaceae": "Monocotiledóneas",
    "Arecaceae": "Monocotiledóneas",
    "Asparagaceae": "Monocotiledóneas",
    "Asphodelaceae": "Monocotiledóneas",
    "Bromeliaceae": "Monocotiledóneas",
    "Dracaenaceae": "Monocotiledóneas",
    "Heliconiaceae": "Monocotiledóneas",
    "Liliaceae": "Monocotiledóneas",
    "Musaceae": "Monocotiledóneas",
    "Pandanaceae": "Monocotiledóneas",
    "Poaceae": "Monocotiledóneas",
    "Strelitziaceae": "Monocotiledóneas",
    "Xanthorrhoeaceae": "Monocotiledóneas",

    # Angiospermas basales (Grado ANA y Magnólidas)
    "Annonaceae": "Angiospermas basales",
    "Aristolochiaceae": "Angiospermas basales",
    "Canellaceae": "Angiospermas basales",
    "Hernandiaceae": "Angiospermas basales",
    "Lauraceae": "Angiospermas basales",
    "Magnoliaceae": "Angiospermas basales",
    "Myristicaceae": "Angiospermas basales",
    "Nymphaeaceae": "Angiospermas basales",
    "Piperaceae": "Angiospermas basales",
    "Winteraceae": "Angiospermas basales",

    # Eudicotiledóneas basales (Ranunculales, Proteales, Buxales)
    "Berberidaceae": "Eudicotiledóneas basales",
    "Buxaceae": "Eudicotiledóneas basales",
    "Menispermaceae": "Eudicotiledóneas basales",
    "Papaveraceae": "Eudicotiledóneas basales",
    "Platanaceae": "Eudicotiledóneas basales",
    "Proteaceae": "Eudicotiledóneas basales",
    "Ranunculaceae": "Eudicotiledóneas basales",

    # Eudicotiledóneas rósidas (incluye Saxifragales, Fábidas y Málvidas)
    "Altingiaceae": "Eudicotiledóneas rósidas",
    "Anacardiaceae": "Eudicotiledóneas rósidas",
    "Betulaceae": "Eudicotiledóneas rósidas",
    "Bixaceae": "Eudicotiledóneas rósidas",
    "Burseraceae": "Eudicotiledóneas rósidas",
    "Cannabaceae": "Eudicotiledóneas rósidas",
    "Caricaceae": "Eudicotiledóneas rósidas",
    "Casuarinaceae": "Eudicotiledóneas rósidas",
    "Celastraceae": "Eudicotiledóneas rósidas",
    "Clusiaceae": "Eudicotiledóneas rósidas",
    "Combretaceae": "Eudicotiledóneas rósidas",
    "Crassulaceae": "Eudicotiledóneas rósidas",
    "Cucurbitaceae": "Eudicotiledóneas rósidas",
    "Euphorbiaceae": "Eudicotiledóneas rósidas",
    "Fabaceae": "Eudicotiledóneas rósidas",
    "Fagaceae": "Eudicotiledóneas rósidas",
    "Juglandaceae": "Eudicotiledóneas rósidas",
    "Lythraceae": "Eudicotiledóneas rósidas",
    "Malpighiaceae": "Eudicotiledóneas rósidas",
    "Malvaceae": "Eudicotiledóneas rósidas",
    "Meliaceae": "Eudicotiledóneas rósidas",
    "Moraceae": "Eudicotiledóneas rósidas",
    "Moringaceae": "Eudicotiledóneas rósidas",
    "Myrtaceae": "Eudicotiledóneas rósidas",
    "Onagraceae": "Eudicotiledóneas rósidas",
    "Oxalidaceae": "Eudicotiledóneas rósidas",
    "Passifloraceae": "Eudicotiledóneas rósidas",
    "Phyllanthaceae": "Eudicotiledóneas rósidas",
    "Rhamnaceae": "Eudicotiledóneas rósidas",
    "Rosaceae": "Eudicotiledóneas rósidas",
    "Rutaceae": "Eudicotiledóneas rósidas",
    "Salicaceae": "Eudicotiledóneas rósidas",
    "Sapindaceae": "Eudicotiledóneas rósidas",
    "Simaroubaceae": "Eudicotiledóneas rósidas",
    "Ulmaceae": "Eudicotiledóneas rósidas",
    "Urticaceae": "Eudicotiledóneas rósidas",
    "Vitaceae": "Eudicotiledóneas rósidas",
    "Zygophyllaceae": "Eudicotiledóneas rósidas",

    # Eudicotiledóneas superastéridas (Caryophyllales, Santalales, etc.)
    "Aizoaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Amaranthaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Cactaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Caryophyllaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Nyctaginaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Phytolaccaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Polygonaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Portulacaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",
    "Tamaricaceae": "Eudicotiledóneas superastéridas (Caryophyllales y afines)",

    # Eudicotiledóneas astéridas (Cornales, Ericales, Lámidas y Campanúlidas)
    "Acanthaceae": "Eudicotiledóneas astéridas",
    "Adoxaceae": "Eudicotiledóneas astéridas",
    "Apocynaceae": "Eudicotiledóneas astéridas",
    "Araliaceae": "Eudicotiledóneas astéridas",
    "Asteraceae": "Eudicotiledóneas astéridas",
    "Bignoniaceae": "Eudicotiledóneas astéridas",
    "Boraginaceae": "Eudicotiledóneas astéridas",
    "Caprifoliaceae": "Eudicotiledóneas astéridas",
    "Convolvulaceae": "Eudicotiledóneas astéridas",
    "Cordiaceae": "Eudicotiledóneas astéridas",
    "Ebenaceae": "Eudicotiledóneas astéridas",
    "Ericaceae": "Eudicotiledóneas astéridas",
    "Lamiaceae": "Eudicotiledóneas astéridas",
    "Namaceae": "Eudicotiledóneas astéridas",
    "Oleaceae": "Eudicotiledóneas astéridas",
    "Pittosporaceae": "Eudicotiledóneas astéridas",
    "Polemoniaceae": "Eudicotiledóneas astéridas",
    "Primulaceae": "Eudicotiledóneas astéridas",
    "Rubiaceae": "Eudicotiledóneas astéridas",
    "Sapotaceae": "Eudicotiledóneas astéridas",
    "Scrophulariaceae": "Eudicotiledóneas astéridas",
    "Solanaceae": "Eudicotiledóneas astéridas",
    "Verbenaceae": "Eudicotiledóneas astéridas",
    "Viburnaceae": "Eudicotiledóneas astéridas",
}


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
    - Híbridos: *Género* × *especie* (o × *Género especie* en notogéneros)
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


def clave_orden_alfabetico(texto_plano):
    """
    Genera una clave de ordenamiento alfabético normalizada sin acentos ni signo '×'.
    """
    limpio = re.sub(r'[×]', '', texto_plano)
    limpio = re.sub(r'\s+', ' ', limpio).strip().lower()
    normalizado = unicodedata.normalize('NFKD', limpio)
    return ''.join(c for c in normalizado if not unicodedata.combining(c))


def normalizar_familia(familia_raw):
    """
    Extrae el nombre base de la familia (p. ej. 'Fabaceae (subfam. Mimosoideae)' -> 'Fabaceae')
    y corrige erratas conocidas en el XML.
    """
    if not familia_raw:
        return "Sin familia especificada"
    limpia = re.sub(r'\s*\(.*?\)', '', familia_raw).strip()
    limpia = re.sub(r'\s+', ' ', limpia)
    if not limpia:
        return "Sin familia especificada"
    return NORMALIZACION_FAMILIAS.get(limpia, limpia)


def obtener_taxon_superior(familia_normalizada):
    """
    Devuelve el taxón superior correspondiente a la familia botánica.
    """
    return FAMILIA_A_TAXON_SUPERIOR.get(
        familia_normalizada,
        "Otros taxones (sin clasificar)"
    )


def extraer_especies_desde_xml(archivo_xml):
    """
    Lee el archivo XML y extrae la lista estructurada de especies.
    """
    tree = ET.parse(archivo_xml)
    root = tree.getroot()

    especies = []
    for ficha in root.findall('ficha'):
        taxonomia = ficha.find('taxonomia')
        if taxonomia is None:
            continue

        elem_cientifico = taxonomia.find('nombre_cientifico')
        elem_comun = taxonomia.find('nombre_comun')

        nombre_cientifico_plano = re.sub(
            r'\s+', ' ', "".join(elem_cientifico.itertext()) if elem_cientifico is not None else ""
        ).strip()
        nombre_comun = re.sub(
            r'\s+', ' ', "".join(elem_comun.itertext()) if elem_comun is not None else ""
        ).strip()

        if not nombre_cientifico_plano:
            continue

        familia_raw = ""
        datos = ficha.find('datos_caracteristicas')
        if datos is not None:
            elem_familia = datos.find('familia')
            if elem_familia is not None:
                familia_raw = "".join(elem_familia.itertext()).strip()

        familia_norm = normalizar_familia(familia_raw)
        taxon_superior = obtener_taxon_superior(familia_norm)
        nombre_cientifico_md = formatear_nombre_cientifico_md(elem_cientifico)

        especies.append({
            'clave_orden': clave_orden_alfabetico(nombre_cientifico_plano),
            'cientifico_md': nombre_cientifico_md,
            'comun': nombre_comun,
            'familia': familia_norm,
            'taxon_superior': taxon_superior,
        })

    return especies


def formatear_entrada_especie(esp):
    """Formatea una especie como '*Nombre científico* [Nombre común]'."""
    if esp['comun']:
        return f"{esp['cientifico_md']} [{esp['comun']}]"
    return esp['cientifico_md']


def generar_lista_alfabetica_md(especies, archivo_md_salida, titulo="Lista Alfabética de Especies de Árboles"):
    """
    Genera el archivo Markdown enumerado y ordenado alfabéticamente (lista_especies.md).
    """
    especies_ordenadas = sorted(especies, key=lambda x: x['clave_orden'])

    lineas_md = [
        f"# {titulo}",
        "",
        f"Total de especies registradas: {len(especies_ordenadas)}",
        ""
    ]

    for idx, esp in enumerate(especies_ordenadas, start=1):
        lineas_md.append(f"{idx}. {formatear_entrada_especie(esp)}")

    with open(archivo_md_salida, 'w', encoding='utf-8') as f:
        f.write("\n".join(lineas_md) + "\n")

    print(f"Lista alfabética generada ({len(especies_ordenadas)} especies) en: {archivo_md_salida}")


def generar_lista_por_familias_md(especies, archivo_md_salida, titulo="Lista Jerárquica de Especies por Taxón Superior y Familia"):
    """
    Genera el archivo Markdown no enumerado y agrupado jerárquicamente por taxón superior
    y familia, manteniendo sangría a la izquierda para reflejar la jerarquía.
    """
    agrupado = defaultdict(lambda: defaultdict(list))
    for esp in especies:
        agrupado[esp['taxon_superior']][esp['familia']].append(esp)

    lineas_md = [
        f"# {titulo}",
        "",
        f"Total de especies registradas: {len(especies)}",
        ""
    ]

    # Recorrer taxones superiores en orden sistemático (y cualquier otro adicional al final)
    taxones_presentes = [t for t in ORDEN_TAXONES_SUPERIORES if t in agrupado]
    for t_extra in sorted(agrupado.keys()):
        if t_extra not in taxones_presentes:
            taxones_presentes.append(t_extra)

    for taxon in taxones_presentes:
        familias_dict = agrupado[taxon]
        total_taxon = sum(len(lista) for lista in familias_dict.values())
        lineas_md.append(f"- **{taxon}** ({total_taxon})")

        for familia in sorted(familias_dict.keys(), key=clave_orden_alfabetico):
            lista_esp = sorted(familias_dict[familia], key=lambda x: x['clave_orden'])
            lineas_md.append(f"  - **{familia}** ({len(lista_esp)})")
            for esp in lista_esp:
                lineas_md.append(f"    - {formatear_entrada_especie(esp)}")

    with open(archivo_md_salida, 'w', encoding='utf-8') as f:
        f.write("\n".join(lineas_md) + "\n")

    print(f"Lista por familias generada ({len(especies)} especies) en: {archivo_md_salida}")


def generar_listas_desde_xml(archivo_xml, archivo_alfabetica="lista_especies.md", archivo_familias="lista_por_familias.md"):
    """
    Procesa el XML maestro y genera ambos archivos Markdown.
    """
    especies = extraer_especies_desde_xml(archivo_xml)
    generar_lista_alfabetica_md(especies, archivo_alfabetica)
    generar_lista_por_familias_md(especies, archivo_familias)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description="Genera dos listas en Markdown desde Fichas_XML: una alfabética enumerada y otra jerárquica por taxón superior y familia."
    )
    parser.add_argument(
        "xml_entrada",
        nargs="?",
        default="fichas_arboles.xml",
        help="Ruta al archivo XML de entrada (por defecto: fichas_arboles.xml)"
    )
    parser.add_argument(
        "-o", "--out-alfabetica",
        default="lista_especies.md",
        help="Ruta del archivo Markdown alfabético (por defecto: lista_especies.md)"
    )
    parser.add_argument(
        "-f", "--out-familias",
        default="lista_por_familias.md",
        help="Ruta del archivo Markdown jerárquico por familias (por defecto: lista_por_familias.md)"
    )
    args = parser.parse_args()
    generar_listas_desde_xml(args.xml_entrada, args.out_alfabetica, args.out_familias)
