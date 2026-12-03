import os
import glob
import re
from bs4 import BeautifulSoup, NavigableString, Tag
import xml.etree.ElementTree as ET

# Conjunto de etiquetas de formato inline a preservar
INLINE_TAGS = {'i', 'b', 'em', 'strong', 'sub', 'sup', 'span', 'a', 'u', 'code', 'small'}


def slugify_tag(text):
    """Convierte un texto de etiqueta (ej. 'Lista Roja UICN:') en un nombre de etiqueta XML válido."""
    text = text.rstrip(':').strip().lower()
    replacements = {
        'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u', 'ñ': 'n',
        'ü': 'u', '–': '_', '-': '_'
    }
    for orig, repl in replacements.items():
        text = text.replace(orig, repl)
    text = re.sub(r'[^a-z0-9_]', '_', text)
    text = re.sub(r'_+', '_', text).strip('_')
    return text


def bs4_to_etree_content(bs4_element, et_parent):
    """
    Copia el contenido interno de bs4_element al elemento ElementTree et_parent,
    preservando etiquetas de formato inline (<i>, <b>, <em>, <strong>, etc.).
    """
    if bs4_element is None:
        return
    for child in bs4_element.children:
        if isinstance(child, NavigableString):
            text = str(child)
            if len(et_parent) == 0:
                et_parent.text = (et_parent.text or "") + text
            else:
                et_parent[-1].tail = (et_parent[-1].tail or "") + text
        elif isinstance(child, Tag):
            sub_elem = ET.SubElement(et_parent, child.name)
            for k, v in child.attrs.items():
                if isinstance(v, list):
                    v = " ".join(v)
                sub_elem.set(k, v)
            bs4_to_etree_content(child, sub_elem)


def clean_element_text(et_elem):
    """Elimina saltos de línea y espacios de formato innecesarios al inicio y final del nodo XML."""
    if et_elem.text:
        et_elem.text = et_elem.text.lstrip('\n\r\t ')
    if len(et_elem) > 0:
        if et_elem[-1].tail:
            et_elem[-1].tail = et_elem[-1].tail.rstrip('\n\r\t ')
    elif et_elem.text:
        et_elem.text = et_elem.text.rstrip('\n\r\t ')


def procesar_ficha_html(filepath):
    """Extrae toda la información estructurada de un archivo HTML de ficha de árbol."""
    filename = os.path.basename(filepath)
    with open(filepath, 'r', encoding='utf-8') as f:
        soup = BeautifulSoup(f.read(), 'html.parser')

    ficha_elem = ET.Element('ficha')
    ficha_elem.set('archivo', filename)

    # 1. Información del Archivo / Documento
    meta_elem = ET.SubElement(ficha_elem, 'metadata_archivo')
    ET.SubElement(meta_elem, 'nombre_archivo').text = filename
    title_tag = soup.find('title')
    ET.SubElement(meta_elem, 'titulo_documento').text = title_tag.get_text(strip=True) if title_tag else ''

    # 2. Etiquetas Superiores
    etiquetas_elem = ET.SubElement(ficha_elem, 'etiquetas_superiores')
    etq_izq = soup.select_one('.etiqueta-superior.etiqueta-izquierda')
    etq_der = soup.select_one('.etiqueta-superior.etiqueta-derecha')

    node_izq = ET.SubElement(etiquetas_elem, 'frecuencia_abundancia')
    bs4_to_etree_content(etq_izq, node_izq)
    clean_element_text(node_izq)

    node_der = ET.SubElement(etiquetas_elem, 'tipo_hojas')
    bs4_to_etree_content(etq_der, node_der)
    clean_element_text(node_der)

    # 3. Encabezado Taxonómico
    tax_elem = ET.SubElement(ficha_elem, 'taxonomia')
    nom_comun = soup.select_one('.nombre-comun')
    node_nc = ET.SubElement(tax_elem, 'nombre_comun')
    bs4_to_etree_content(nom_comun, node_nc)
    clean_element_text(node_nc)

    nom_cient = soup.select_one('.nombre-cientifico')
    if nom_cient:
        i_tag = nom_cient.find('i')
        autor_tag = nom_cient.select_one('.autor')

        nombre_sp = i_tag.get_text(strip=True) if i_tag else ''
        autor_sp = autor_tag.get_text(strip=True) if autor_tag else ''

        ET.SubElement(tax_elem, 'nombre_cientifico').text = nombre_sp
        ET.SubElement(tax_elem, 'autor_taxonomico').text = autor_sp
        ET.SubElement(tax_elem, 'nombre_completo').text = f"{nombre_sp} {autor_sp}".strip()

    # 4. Datos Estructurados (Campos de Bloque de Datos)
    datos_elem = ET.SubElement(ficha_elem, 'datos_caracteristicas')
    bloques = soup.select('.bloque-datos')
    for b in bloques:
        etq_span = b.find('span', class_='etiqueta')
        if etq_span:
            etiqueta_texto = etq_span.get_text(strip=True).rstrip(':')
            etq_span.extract()  # Remueve el span de la etiqueta

            tag_name = slugify_tag(etiqueta_texto)
            dato_sub = ET.SubElement(datos_elem, tag_name)
            bs4_to_etree_content(b, dato_sub)
            clean_element_text(dato_sub)
            dato_sub.set('etiqueta_original', etiqueta_texto)

    # 5. Notas / Descripción General
    notas_div = soup.select_one('.notas')
    if notas_div:
        notas_elem = ET.SubElement(ficha_elem, 'notas')
        bs4_to_etree_content(notas_div, notas_elem)
        clean_element_text(notas_elem)
    else:
        ET.SubElement(ficha_elem, 'notas')

    # 6. Imágenes (rutas, pies de foto y alt)
    imgs_elem = ET.SubElement(ficha_elem, 'imagenes')
    img_container = soup.select_one('.imagenes')
    if img_container:
        for div_img in img_container.find_all('div', recursive=False):
            img_tag = div_img.find('img')
            pie_div = div_img.find('div', class_='pie')
            if img_tag:
                item_img = ET.SubElement(imgs_elem, 'imagen')
                ET.SubElement(item_img, 'ruta').text = img_tag.get('src', '')
                if img_tag.get('alt'):
                    ET.SubElement(item_img, 'alt').text = img_tag.get('alt', '')

                pie_elem = ET.SubElement(item_img, 'pie_de_foto')
                bs4_to_etree_content(pie_div, pie_elem)
                clean_element_text(pie_elem)

    # 7. Referencias Bibliográficas (separadas por <br>)
    refs_elem = ET.SubElement(ficha_elem, 'referencias')
    ref_div = soup.select_one('.referencias')
    if ref_div:
        refs_container = []
        current_ref_nodes = []
        for child in ref_div.children:
            if isinstance(child, Tag) and child.name == 'br':
                if current_ref_nodes:
                    refs_container.append(current_ref_nodes)
                    current_ref_nodes = []
            else:
                current_ref_nodes.append(child)
        if current_ref_nodes:
            refs_container.append(current_ref_nodes)

        for nodes in refs_container:
            temp_soup = BeautifulSoup("<div></div>", "html.parser").find("div")
            for n in nodes:
                temp_soup.append(n.extract() if isinstance(n, Tag) else str(n))

            ref_sub = ET.SubElement(refs_elem, 'referencia')
            bs4_to_etree_content(temp_soup, ref_sub)
            clean_element_text(ref_sub)

            if not (ref_sub.text or len(ref_sub)):
                refs_elem.remove(ref_sub)

    return ficha_elem


def convertir_carpeta_html_a_xml(carpeta_origen, archivo_xml_salida):
    """Procesa todos los archivos HTML de una carpeta y genera un único archivo XML estructurado."""
    root = ET.Element('fichas_arboles')
    root.set('total_fichas', '0')

    patron = os.path.join(carpeta_origen, '*.html')
    archivos = sorted(glob.glob(patron))

    for filepath in archivos:
        ficha_xml = procesar_ficha_html(filepath)
        root.append(ficha_xml)

    root.set('total_fichas', str(len(archivos)))

    # Indentación XML jerárquica
    ET.indent(root, space="  ")

    # Limpieza final de tails en etiquetas inline para evitar saltos indeseados
    for el in root.iter():
        if len(el) > 0 and all(c.tag in INLINE_TAGS for c in el):
            if el[-1].tail:
                el[-1].tail = el[-1].tail.rstrip('\n\r\t ')

    xml_header = '<?xml version="1.0" encoding="utf-8"?>\n'
    xml_content = xml_header + ET.tostring(root, encoding='utf-8').decode('utf-8') + '\n'

    with open(archivo_xml_salida, 'w', encoding='utf-8') as f:
        f.write(xml_content)

    print(f"Procesados {len(archivos)} archivos HTML.")
    print(f"Archivo XML generado con éxito: {archivo_xml_salida}")


if __name__ == '__main__':
    convertir_carpeta_html_a_xml('./fichas_iniciales', './fichas_arboles.xml')