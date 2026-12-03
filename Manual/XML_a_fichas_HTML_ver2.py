import os
import xml.etree.ElementTree as ET

# Definición de campos correspondientes a la columna izquierda
COL1_TAGS = {
    'familia', 'grupo', 'sinonimos', 'otros_nombres_comunes', 'nombres_comunes',
    'origen', 'procedencia_geografica', 'lista_roja_uicn',
    'estatus_en_la_lista_roja_uicn', 'nom_059_semarnat_2010',
    'presencia_en_cus_metropolitanos'
}


def get_inner_xml_html(elem):
    """
    Regresa el contenido HTML interno de un elemento XML ElementTree,
    preservando etiquetas inline como <i>, <b>, <span>, etc.
    """
    if elem is None:
        return ""
    if len(elem) == 0:
        return elem.text or ""

    parts = [elem.text or ""]
    for child in elem:
        # ET.tostring serializa el tag del hijo, sus subelementos y su tail
        child_str = ET.tostring(child, encoding='utf-8').decode('utf-8')
        parts.append(child_str)
    return "".join(parts).strip()


def generar_html_ficha(ficha_elem, archivo_css="ficha.css"):
    """
    Genera el string HTML completo de una ficha respetando al 100%
    la estructura original del documento de referencia.
    """
    # 1. Nombre de archivo y título
    meta = ficha_elem.find('metadata_archivo')
    filename = ficha_elem.attrib.get('archivo')
    if not filename and meta is not None and meta.find('nombre_archivo') is not None:
        filename = meta.find('nombre_archivo').text

    titulo_doc = ""
    if meta is not None and meta.find('titulo_documento') is not None:
        titulo_doc = meta.find('titulo_documento').text or ""

    # 2. Etiquetas superiores
    frecuencia_txt, tipo_hojas_txt = "", ""
    etiquetas_sup = ficha_elem.find('etiquetas_superiores')
    if etiquetas_sup is not None:
        frec_node = etiquetas_sup.find('frecuencia_abundancia')
        if frec_node is not None:
            frecuencia_txt = get_inner_xml_html(frec_node)
        hojas_node = etiquetas_sup.find('tipo_hojas')
        if hojas_node is not None:
            tipo_hojas_txt = get_inner_xml_html(hojas_node)

    # 3. Encabezado taxonómico
    nom_comun_txt, nom_cient_txt, autor_txt = "", "", ""
    tax = ficha_elem.find('taxonomia')
    if tax is not None:
        nc_node = tax.find('nombre_comun')
        if nc_node is not None:
            nom_comun_txt = get_inner_xml_html(nc_node)
        nci_node = tax.find('nombre_cientifico')
        if nci_node is not None:
            nom_cient_txt = get_inner_xml_html(nci_node)
        aut_node = tax.find('autor_taxonomico')
        if aut_node is not None:
            autor_txt = get_inner_xml_html(aut_node)

    # 4. Clasificación de datos en 2 columnas (datos-superiores)
    col1_blocks = []
    col2_blocks = []

    datos_elem = ficha_elem.find('datos_caracteristicas')
    if datos_elem is not None:
        for campo in datos_elem:
            etiqueta_orig = campo.attrib.get('etiqueta_original', campo.tag.replace('_', ' ').capitalize())
            valor_html = get_inner_xml_html(campo)
            block_html = f'      <div class="bloque-datos"><span class="etiqueta">{etiqueta_orig}:</span> {valor_html}</div>'

            if campo.tag in COL1_TAGS:
                col1_blocks.append(block_html)
            else:
                col2_blocks.append(block_html)

    # 5. Notas
    notas_txt = ""
    notas_elem = ficha_elem.find('notas')
    if notas_elem is not None:
        notas_txt = get_inner_xml_html(notas_elem)

    # 6. Galería de imágenes
    imagenes_html = []
    imgs_elem = ficha_elem.find('imagenes')
    if imgs_elem is not None:
        for img in imgs_elem.findall('imagen'):
            ruta = get_inner_xml_html(img.find('ruta')) if img.find('ruta') is not None else ""
            alt_node = img.find('alt')
            alt_attr = f' alt="{get_inner_xml_html(alt_node)}"' if alt_node is not None and alt_node.text else ''
            pie_node = img.find('pie_de_foto')
            pie_txt = get_inner_xml_html(pie_node) if pie_node is not None else ""

            img_card = (
                f'    <div>\n'
                f'      <div class="imagen"><img src="{ruta}"{alt_attr} width="100%" height="100%" style="object-fit: cover;"></div>\n'
                f'      <div class="pie">{pie_txt}</div>\n'
                f'    </div>'
            )
            imagenes_html.append(img_card)

    # 7. Referencias bibliográficas
    referencias_html = []
    refs_elem = ficha_elem.find('referencias')
    if refs_elem is not None:
        for ref in refs_elem.findall('referencia'):
            ref_txt = get_inner_xml_html(ref)
            if ref_txt:
                referencias_html.append(f'  {ref_txt}<br>')

    # Construcción HTML
    lines = [
        '<!DOCTYPE html>',
        '<html lang="es">',
        '<head>',
        '  <meta charset="UTF-8">',
        f'  <title>{titulo_doc}</title>',
        f'  <link rel="stylesheet" href="{archivo_css}">',
        '</head>',
        '<body>',
        '<div class="ficha">'
    ]

    if frecuencia_txt:
        lines.append(f'  <div class="etiqueta-superior etiqueta-izquierda">{frecuencia_txt}</div>')
    if tipo_hojas_txt:
        lines.append(f'  <div class="etiqueta-superior etiqueta-derecha">{tipo_hojas_txt}</div>')

    lines.append('')
    lines.append('  <div>')
    lines.append('    <div class="encabezado">')
    lines.append('      <div class="fila-encabezado">')
    lines.append(f'        <div class="nombre-comun">{nom_comun_txt}</div>')

    autor_span = f' <span class="autor">{autor_txt}</span>' if autor_txt else ''
    lines.append(f'        <div class="nombre-cientifico"><i>{nom_cient_txt}</i>{autor_span}</div>')
    lines.append('      </div>')
    lines.append('      <div class="linea-horizontal"></div>')
    lines.append('    </div>')
    lines.append('')
    lines.append('    <div class="datos-superiores">')
    lines.append('      <div class="columna">')
    lines.extend(col1_blocks)
    lines.append('      </div>')
    lines.append('      <div class="columna">')
    lines.extend(col2_blocks)
    lines.append('      </div>')
    lines.append('    </div>')
    lines.append('')

    if notas_txt:
        lines.append('    <div class="notas">')
        lines.append(f'      {notas_txt}')
        lines.append('    </div>')
        lines.append('')

    if imagenes_html:
        lines.append('    <div class="imagenes">')
        lines.extend(imagenes_html)
        lines.append('    </div>')

    lines.append('  </div>')
    lines.append('')

    if referencias_html:
        lines.append('<div class="referencias">')
        lines.extend(referencias_html)
        lines.append('</div>')

    lines.append('</div>')
    lines.append('</body>')
    lines.append('</html>')

    return filename, '\n'.join(lines) + '\n'


def convertir_xml_a_html_fichas(archivo_xml, carpeta_salida="fichas_html_generadas", archivo_css="ficha.css"):
    """
    Procesa un XML de fichas y genera los archivos HTML individuales en carpeta_salida.
    """
    os.makedirs(carpeta_salida, exist_ok=True)
    tree = ET.parse(archivo_xml)
    root = tree.getroot()

    count = 0
    for ficha in root.findall('ficha'):
        filename, html_content = generar_html_ficha(ficha, archivo_css=archivo_css)
        ruta_archivo = os.path.join(carpeta_salida, filename)
        with open(ruta_archivo, 'w', encoding='utf-8') as f:
            f.write(html_content)
        count += 1

    print(f"Procesadas {count} fichas desde XML. Archivos guardados en '{carpeta_salida}'.")


if __name__ == '__main__':
    convertir_xml_a_html_fichas('./fichas_arboles.xml', carpeta_salida='./fichas_generadas', archivo_css='ficha.css')