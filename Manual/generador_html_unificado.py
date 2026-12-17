import argparse
import os
import re
import xml.etree.ElementTree as ET

# Campos que corresponden a la columna izquierda (datos-superiores)
COL1_TAGS = {
    'familia',
    'grupo',
    'sinonimos',
    'nombres_comunes',
    'otros_nombres_comunes',
    'origen',
    'procedencia_geografica',
    'lista_roja_uicn',
    'estatus_en_la_lista_roja_uicn',
    'nom_059_semarnat_2010',
    'presencia_en_cus_metropolitanos',
}

MARCADORES_NORMALES = {
    '×', 'x', 'subsp.', 'ssp.', 'var.', 'subvar.', 'f.', 'fo.', 'forma',
    'nothosubsp.', 'nothovar.', 'cv.'
}


def get_inner_xml_html(elem):
    """
    Regresa el contenido HTML interno de un elemento XML ElementTree,
    preservando etiquetas inline como <i>, <b>, <span>, etc.
    """
    if elem is None:
        return ""
    if len(elem) == 0:
        return (elem.text or "").strip()
    parts = [elem.text or ""]
    for child in elem:
        child_str = ET.tostring(child, encoding='utf-8').decode('utf-8')
        parts.append(child_str)
    return re.sub(r'\s+', ' ', "".join(parts)).strip()


def formatear_nombre_cientifico_html(elem_nombre):
    """
    Formatea el nombre científico en HTML preservando <i> en epítetos latinos
    y manteniendo en estilo normal marcadores como '×', 'subsp.' o 'var.'.
    """
    if elem_nombre is None:
        return ""
    if len(elem_nombre) > 0:
        return get_inner_xml_html(elem_nombre)

    texto = re.sub(r'\s+', ' ', (elem_nombre.text or "")).strip()
    if not texto:
        return ""

    tokens = texto.split(' ')
    resultado = []
    buffer_cursiva = []

    def vaciar():
        if buffer_cursiva:
            resultado.append(f"<i>{' '.join(buffer_cursiva)}</i>")
            buffer_cursiva.clear()

    for tok in tokens:
        if tok in MARCADORES_NORMALES or tok.lower() in MARCADORES_NORMALES:
            vaciar()
            resultado.append(tok)
        else:
            buffer_cursiva.append(tok)
    vaciar()
    return " ".join(resultado)


def generar_bloque_ficha_html(ficha_elem):
    """
    Genera el bloque <div class="ficha">...</div> separando el contenido principal
    del bloque inferior (galería de 4 fotos + referencias) para mantener fija la
    posición vertical de las fotografías en todas las fichas.
    """
    # 1. Etiquetas superiores
    frecuencia_txt, tipo_hojas_txt = "", ""
    etiquetas_sup = ficha_elem.find('etiquetas_superiores')
    if etiquetas_sup is not None:
        frecuencia_txt = get_inner_xml_html(etiquetas_sup.find('frecuencia_abundancia'))
        tipo_hojas_txt = get_inner_xml_html(etiquetas_sup.find('tipo_hojas'))

    # 2. Taxonomía
    nom_comun_txt, nom_cient_html, autor_txt = "", "", ""
    tax = ficha_elem.find('taxonomia')
    if tax is not None:
        nom_comun_txt = get_inner_xml_html(tax.find('nombre_comun'))
        nom_cient_html = formatear_nombre_cientifico_html(tax.find('nombre_cientifico'))
        autor_txt = get_inner_xml_html(tax.find('autor_taxonomico'))

    # 3. Datos y características en dos columnas
    col1_blocks = []
    col2_blocks = []
    datos_elem = ficha_elem.find('datos_caracteristicas')
    if datos_elem is not None:
        for campo in datos_elem:
            etiqueta_orig = campo.attrib.get(
                'etiqueta_original',
                campo.tag.replace('_', ' ').capitalize()
            )
            valor_html = get_inner_xml_html(campo)
            block_html = (
                f'          <div class="bloque-datos">'
                f'<span class="etiqueta">{etiqueta_orig}:</span> {valor_html}</div>'
            )
            if campo.tag in COL1_TAGS:
                col1_blocks.append(block_html)
            else:
                col2_blocks.append(block_html)

    # 4. Notas
    notas_txt = get_inner_xml_html(ficha_elem.find('notas'))

    # 5. Galería de imágenes
    imagenes_html = []
    imgs_elem = ficha_elem.find('imagenes')
    if imgs_elem is not None:
        for img in imgs_elem.findall('imagen'):
            ruta = get_inner_xml_html(img.find('ruta'))
            alt_node = img.find('alt')
            alt_txt = get_inner_xml_html(alt_node) if alt_node is not None else ""
            alt_attr = f' alt="{alt_txt}"' if alt_txt else ''
            pie_txt = get_inner_xml_html(img.find('pie_de_foto'))

            img_card = (
                f'        <div class="tarjeta-imagen">\n'
                f'          <div class="imagen"><img src="{ruta}"{alt_attr}></div>\n'
                f'          <div class="pie">{pie_txt}</div>\n'
                f'        </div>'
            )
            imagenes_html.append(img_card)

    # 6. Referencias bibliográficas
    referencias_html = []
    refs_elem = ficha_elem.find('referencias')
    if refs_elem is not None:
        for ref in refs_elem.findall('referencia'):
            ref_txt = get_inner_xml_html(ref)
            if ref_txt:
                referencias_html.append(f'        {ref_txt}<br>')

    # Ensamblado del bloque <div class="ficha">
    archivo_id = ficha_elem.attrib.get('archivo', '').replace('.html', '')
    id_attr = f' id="{archivo_id}"' if archivo_id else ''

    lines = [f'  <div class="ficha"{id_attr}>']

    if frecuencia_txt:
        lines.append(f'    <div class="etiqueta-superior etiqueta-izquierda">{frecuencia_txt}</div>')
    if tipo_hojas_txt:
        lines.append(f'    <div class="etiqueta-superior etiqueta-derecha">{tipo_hojas_txt}</div>')

    # Bloque superior: contenido principal
    lines.append('    <div class="contenido-principal">')
    lines.append('      <div class="encabezado">')
    lines.append('        <div class="fila-encabezado">')
    lines.append(f'          <div class="nombre-comun">{nom_comun_txt}</div>')
    autor_span = f' <span class="autor">{autor_txt}</span>' if autor_txt else ''
    lines.append(f'          <div class="nombre-cientifico">{nom_cient_html}{autor_span}</div>')
    lines.append('        </div>')
    lines.append('        <div class="linea-horizontal"></div>')
    lines.append('      </div>')

    lines.append('      <div class="datos-superiores">')
    lines.append('        <div class="columna">')
    lines.extend(col1_blocks)
    lines.append('        </div>')
    lines.append('        <div class="columna">')
    lines.extend(col2_blocks)
    lines.append('        </div>')
    lines.append('      </div>')

    if notas_txt:
        lines.append('      <div class="notas">')
        lines.append(f'        {notas_txt}')
        lines.append('      </div>')
    lines.append('    </div>')

    # Bloque inferior: 4 fotos + referencias ancladas en posición uniforme
    lines.append('    <div class="bloque-inferior">')
    if imagenes_html:
        lines.append('      <div class="imagenes">')
        lines.extend(imagenes_html)
        lines.append('      </div>')

    lines.append('      <div class="referencias">')
    if referencias_html:
        lines.extend(referencias_html)
    lines.append('      </div>')
    lines.append('    </div>')

    lines.append('  </div>')
    return '\n'.join(lines)


def convertir_xml_a_html_unificado(
    archivo_xml,
    archivo_html_salida="fichas_arboles_impresion.html",
    archivo_css="ficha_carta.css",
    ordenar=False,
    titulo="Catálogo de Árboles — Fichas Técnicas",
):
    """
    Lee el XML de fichas y genera únicamente el archivo HTML unificado,
    enlazando la hoja de estilos externa (por defecto: ficha_carta.css).
    """
    tree = ET.parse(archivo_xml)
    root = tree.getroot()
    fichas = root.findall('ficha')

    if ordenar:
        def clave_orden(f):
            tax = f.find('taxonomia')
            nc = tax.find('nombre_cientifico') if tax is not None else None
            txt = "".join(nc.itertext()).strip().lower() if nc is not None else ""
            return txt.replace('×', '').strip()
        fichas = sorted(fichas, key=clave_orden)

    bloques_fichas = [generar_bloque_ficha_html(f) for f in fichas]

    html_completo = "\n".join([
        '<!DOCTYPE html>',
        '<html lang="es">',
        '<head>',
        '  <meta charset="UTF-8">',
        f'  <title>{titulo}</title>',
        f'  <link rel="stylesheet" href="{archivo_css}">',
        '</head>',
        '<body>',
        "\n\n".join(bloques_fichas),
        '</body>',
        '</html>',
        ''
    ])

    carpeta_html = os.path.dirname(os.path.abspath(archivo_html_salida))
    os.makedirs(carpeta_html, exist_ok=True)
    with open(archivo_html_salida, 'w', encoding='utf-8') as f_out:
        f_out.write(html_completo)

    print(f"Documento HTML unificado generado con {len(fichas)} fichas en: {archivo_html_salida}")
    print(f"Enlazado a la hoja de estilos externa: {archivo_css}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description="Genera un solo documento HTML imprimible en hojas tamaño carta (una ficha por página) desde Fichas_XML."
    )
    parser.add_argument(
        "xml",
        nargs="?",
        default="fichas_arboles.xml",
        help="Ruta al archivo XML de fichas (por defecto: fichas_arboles.xml)."
    )
    parser.add_argument(
        "-o", "--out",
        default="fichas_arboles_impresion.html",
        help="Ruta del archivo HTML único de salida (por defecto: fichas_arboles_impresion.html)."
    )
    parser.add_argument(
        "--css",
        default="ficha_carta.css",
        help="Ruta o nombre del archivo CSS externo enlazado en el HTML (por defecto: ficha_carta.css)."
    )
    parser.add_argument(
        "--ordenar",
        action="store_true",
        help="Ordena las fichas alfabéticamente por nombre científico."
    )
    parser.add_argument(
        "--titulo",
        default="Catálogo de Árboles — Fichas Técnicas",
        help="Título del documento HTML."
    )
    args = parser.parse_args()

    convertir_xml_a_html_unificado(
        archivo_xml=args.xml,
        archivo_html_salida=args.out,
        archivo_css=args.css,
        ordenar=args.ordenar,
        titulo=args.titulo,
    )
