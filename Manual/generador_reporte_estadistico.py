import argparse
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# ==============================================================================
# CONFIGURACIÓN DE ESTILO EDITORIAL (PALETA OKABE-ITO COLORBLIND-SAFE)
# ==============================================================================
OKABE_ITO = [
    '#0072B2',  # Azul principal
    '#E69F00',  # Naranja / Ámbar
    '#009E73',  # Verde
    '#D55E00',  # Bermellón / Rojo-naranja
    '#CC79A7',  # Púrpura
    '#56B4E9',  # Azul cielo
    '#F0E442',  # Amarillo
    '#4D4D4D',  # Gris oscuro
]

COLOR_INK = '#222222'
COLOR_SUBTLE = '#555555'
COLOR_MUTE = '#BDBDBD'
COLOR_GRID = '#E6E6E6'
COLOR_SPINE = '#CCCCCC'
COLOR_POSITIVE = '#009E73'
COLOR_NEGATIVE = '#D55E00'
COLOR_WARNING = '#E69F00'

CUS_METROPOLITANOS = [
    'CUAAD', 'CUCBA', 'CUCEA', 'CUCEI',
    'CUCS', 'CUCSH', 'CUGuadalajara', 'CUTonala'
]

UICN_PROTECCION = {'EX', 'EW', 'CR', 'EN', 'VU', 'NT'}

RANGOS_ALTURA = [
    ('≤ 5 m', lambda h: h <= 5),
    ('> 5 – 10 m', lambda h: 5 < h <= 10),
    ('> 10 – 15 m', lambda h: 10 < h <= 15),
    ('> 15 – 20 m', lambda h: 15 < h <= 20),
    ('> 20 – 30 m', lambda h: 20 < h <= 30),
    ('> 30 m', lambda h: h > 30),
]

RANGOS_ESTROBILOS = [
    ('≤ 3 cm', lambda v: v <= 3),
    ('> 3 – 10 cm', lambda v: 3 < v <= 10),
    ('> 10 cm', lambda v: v > 10),
]

TAGS_DATOS_ADICIONALES = [
    'supergrupo',
    'ruderal',
    'medicinal',
    'tipo_hoja',
    'subtipo_hoja',
    'persistencia_hoja',
    'forma_hoja',
    'peciolo',
    'margen_hoja',
    'foliolos_prim_numero',
    'largo_hoja',
    'largo_foliolo',
    'sistema_sexual',
    'inflorescencia',
    'simetria_floral',
    'perianto',
    'sexualidad_floral',
    'fruto',
    'largo_estrobilos_fem',
    'espinas',
    'latex',
    'ramificacion_tallo',
    'filotaxis',
    'roseta_apical',
    'suculencia',
    'particularidades_vegetativas',
    'forma_foliolo',
    'textura_enves',
    'base_hoja',
    'apice_hoja',
    'largo_peciolo',
    'espinas_pareadas',
    'espinas_solitarias',
    'raices_adventicias',
    'madera_tallo',
]


def configurar_estilo_graficos():
    """Configura la tipografía, colores y limpieza visual para todos los gráficos."""
    plt.rcParams.update({
        'figure.facecolor': '#FFFFFF',
        'axes.facecolor': '#FFFFFF',
        'axes.edgecolor': COLOR_SPINE,
        'axes.linewidth': 0.8,
        'axes.titlesize': 13,
        'axes.titleweight': 'bold',
        'axes.labelsize': 10,
        'axes.labelcolor': COLOR_INK,
        'xtick.color': '#4D4D4D',
        'ytick.color': '#4D4D4D',
        'xtick.labelsize': 9.5,
        'ytick.labelsize': 9.5,
        'font.family': 'sans-serif',
        'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'],
        'text.parse_math': False,
        'figure.dpi': 200,
    })


def estilar_ejes(ax, grid_axis='x'):
    """Elimina bordes innecesarios y aplica rejilla sutil."""
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color(COLOR_SPINE)
    ax.spines['bottom'].set_color(COLOR_SPINE)
    ax.set_axisbelow(True)
    ax.grid(False)
    if grid_axis in ('x', 'y', 'both'):
        ax.grid(axis=grid_axis, color=COLOR_GRID, linestyle='-', linewidth=0.7)


def agregar_titulo_y_fuente(fig, ax, titulo, subtitulo, fuente="Fuente: Fichas_XML (Catálogo de Arbolado)"):
    """Añade título editorial de dos niveles y nota de fuente al pie."""
    ax.set_title(titulo, loc='left', fontsize=13, fontweight='bold', color=COLOR_INK, pad=22)
    ax.text(
        0.0, 1.02, subtitulo,
        transform=ax.transAxes,
        fontsize=9.5, color=COLOR_SUBTLE, ha='left', va='bottom'
    )
    fig.text(
        0.01, 0.01, fuente,
        fontsize=8, style='italic', color='#888888', ha='left', va='bottom'
    )


def texto_limpio(elem):
    """Extrae texto plano normalizando espacios."""
    if elem is None:
        return ""
    return re.sub(r'\s+', ' ', "".join(elem.itertext())).strip()


def normalizar_ascii(texto):
    """Convierte a minúsculas sin acentos para comparaciones robustas."""
    if not texto:
        return ""
    nfkd = unicodedata.normalize('NFKD', texto.lower())
    return ''.join(c for c in nfkd if not unicodedata.combining(c))


def limpiar_familia(familia_txt):
    """Normaliza nombres de familias eliminando subfamilias entre paréntesis y erratas."""
    if not familia_txt:
        return "Sin especificar"
    limpia = re.sub(r'\s*\([^)]*\)', '', familia_txt).strip()
    if limpia.lower() == 'cyacadaceae':
        return 'Cycadaceae'
    return limpia


def clasificar_origen(origen_txt, notas_txt=""):
    """
    Clasifica cada especie en 'Nativa' (México / Neotrópico / Mesoamérica) o
    'Exótica' (introducida de otros continentes o regiones fuera de México),
    y devuelve también la macro-región geográfica.
    """
    orig_norm = normalizar_ascii(origen_txt)
    notas_norm = normalizar_ascii(notas_txt)

    if not orig_norm:
        return "Sin especificar", "Sin especificar"

    exoticas_kw = [
        'asia', 'china', 'india', 'japon', 'taiwan', 'birmania', 'myanmar', 'laos',
        'vietnam', 'malasia', 'indonesia', 'nepal', 'sri lanka', 'tailandia', 'corea',
        'australia', 'norfolk', 'oceania', 'nueva guinea', 'java', 'indo-pacifico',
        'africa', 'madagascar', 'mauricio', 'etiopia', 'sudan', 'kenia', 'gabon', 'malawi',
        'sudamerica', 'america del sur', 'brasil', 'argentina', 'bolivia', 'paraguay',
        'uruguay', 'chile', 'peru', 'colombia', 'venezuela', 'andes',
        'eurasia', 'mediterrane', 'grecia', 'iran', 'turquia', 'europa'
    ]

    es_introducida = 'introducid' in orig_norm or 'exotic' in notas_norm
    menciona_mexico = 'mexico' in orig_norm or 'mesoamerica' in orig_norm or 'nativo' in notas_norm
    menciona_neotropico = 'neotropico' in orig_norm or 'america tropical' in orig_norm

    if 'mexico' in orig_norm:
        if any(k in orig_norm for k in ['endemico', 'jalisco', 'oaxaca', 'veracruz', 'zacatecas', 'durango', 'noroeste de mexico', 'occidente de mexico']) or orig_norm.strip() == 'mexico':
            macro = "México (estricto / endémica)"
        else:
            macro = "México y América (Norte/Centro/Caribe)"
    elif menciona_neotropico and not es_introducida:
        macro = "Neotrópico / América tropical"
    elif any(k in orig_norm for k in ['centroamerica', 'america central', 'antillas', 'america del norte']):
        macro = "América Central / Norte / Antillas"
    elif any(k in orig_norm for k in ['asia', 'china', 'india', 'japon', 'taiwan', 'birmania', 'indo-pacifico']):
        macro = "Asia / Indo-Pacífico"
    elif any(k in orig_norm for k in ['africa', 'madagascar', 'mauricio']):
        macro = "África / Madagascar"
    elif any(k in orig_norm for k in ['australia', 'norfolk', 'oceania']):
        macro = "Australia / Oceanía"
    elif any(k in orig_norm for k in ['sudamerica', 'america del sur', 'brasil', 'argentina', 'andes']):
        macro = "Sudamérica"
    elif any(k in orig_norm for k in ['eurasia', 'mediterrane', 'grecia']):
        macro = "Eurasia / Mediterráneo"
    else:
        macro = "Otras regiones"

    if es_introducida:
        return "Exótica", macro
    if menciona_mexico or (menciona_neotropico and not any(k in orig_norm for k in ['africa', 'asia', 'australia'])):
        return "Nativa", macro
    if 'centroamerica' in orig_norm and 'mexico' not in orig_norm:
        return "Exótica", macro
    if any(k in orig_norm for k in exoticas_kw):
        return "Exótica", macro

    return "Exótica", macro


def extraer_codigo_uicn(valor_uicn):
    """Normaliza la categoría de la Lista Roja UICN."""
    if not valor_uicn:
        return "NE"
    texto = valor_uicn.strip()
    lower = texto.lower()
    m = re.match(r'^(EX|EW|CR|EN|VU|NT|LC|DD|NE)\b', texto, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    if 'no evaluad' in lower:
        return 'NE'
    if 'datos insuficientes' in lower or 'datos deficientes' in lower:
        return 'DD'
    if 'preocupación menor' in lower or 'preocupacion menor' in lower:
        return 'LC'
    if 'casi amenazada' in lower:
        return 'NT'
    if 'vulnerable' in lower:
        return 'VU'
    if 'peligro crítico' in lower or 'peligro critico' in lower:
        return 'CR'
    if 'en peligro' in lower:
        return 'EN'
    return 'OTRO'


def parsear_cus(texto_cus):
    """
    Interpreta el campo <presencia_en_cus_metropolitanos> y devuelve la lista
    de Centros Universitarios aplicables, normalizando erratas como 'GUTonala'.
    """
    if not texto_cus:
        return []
    txt = texto_cus.strip()
    txt_norm = txt.replace('GUTonala', 'CUTonala')
    lower = txt_norm.lower()

    if lower == 'todos':
        return list(CUS_METROPOLITANOS)

    if lower.startswith('todos excepto'):
        excluidos = {cu for cu in CUS_METROPOLITANOS if cu.lower() in lower}
        return [cu for cu in CUS_METROPOLITANOS if cu not in excluidos]

    encontrados = []
    for cu in CUS_METROPOLITANOS:
        if re.search(r'\b' + re.escape(cu) + r'\b', txt_norm, re.IGNORECASE):
            encontrados.append(cu)
    return encontrados


def extraer_altura_rango(texto_altura):
    """Extrae (altura_min, altura_max) en metros del campo <altura>."""
    if not texto_altura:
        return None, None
    nums = re.findall(r'(\d+(?:[.,]\d+)?)', texto_altura)
    if not nums:
        return None, None
    valores = [float(n.replace(',', '.')) for n in nums if float(n.replace(',', '.')) <= 100]
    if not valores:
        return None, None
    return min(valores), max(valores)


def clasificar_rango_altura(altura_max):
    """Asigna una altura máxima a su intervalo estándar."""
    for etiqueta, cond in RANGOS_ALTURA:
        if cond(altura_max):
            return etiqueta
    return '> 30 m'


def parsear_rango_da(valor, multiplicar_pares=False):
    """Extrae (vmin, vmax) de cadenas '[min-max]', '[min-max] pares' o números."""
    if not valor or valor in ('NA', 'DD'):
        return None, None
    limpio = valor.replace('[', '').replace(']', '').strip()
    nums = re.findall(r'\d+(?:[.,]\d+)?', limpio)
    if not nums:
        return None, None
    vals = [float(n.replace(',', '.')) for n in nums]
    vmin, vmax = min(vals), max(vals)
    if multiplicar_pares and 'par' in limpio.lower():
        vmin *= 2.0
        vmax *= 2.0
    return vmin, vmax


def clasificar_persistencia_hojas(texto_hojas):
    """Clasifica el follaje según <hojas>: Perenne, Caducifolia o Mixta/No especificada."""
    norm = normalizar_ascii(texto_hojas)
    if not norm:
        return "No especificada"
    tiene_perenne = 'perenne' in norm or 'persistente' in norm or 'siempreverde' in norm
    tiene_caduca = 'caduc' in norm or 'caediz' in norm
    if tiene_perenne and tiene_caduca:
        return "Parcialmente caduca / variable"
    if tiene_perenne:
        return "Perenne / persistente"
    if tiene_caduca:
        return "Caducifolia"
    return "No especificada"


def inferir_tipo_hoja_principal(tipo_hojas_txt, hojas_txt):
    """Infiere 'simple' o 'compuesta' desde <tipo_hojas> / <hojas>."""
    for src in (tipo_hojas_txt, hojas_txt):
        n = normalizar_ascii(src)
        if 'compuest' in n or 'bipinnad' in n or 'imparipinnad' in n or 'paripinnad' in n or 'palmaticompuest' in n or 'trifoliolad' in n:
            return 'compuesta'
        if 'simple' in n or 'acicular' in n or 'escuamiform' in n or 'escamiform' in n or 'cladodio' in n or 'reducida' in n or 'afila' in n:
            return 'simple'
    return 'no especificada'


def inferir_filotaxis_principal(tipo_hojas_txt, hojas_txt):
    """Infiere la filotaxis desde <tipo_hojas> y <hojas>."""
    for src in (tipo_hojas_txt, hojas_txt):
        n = normalizar_ascii(src)
        if not n:
            continue
        if 'verticilad' in n or 'verticilo' in n:
            return 'verticiladas'
        if 'fasciculo' in n:
            return 'en fascículos'
        if 'roseta' in n:
            return 'en rosetas'
        if 'opuest' in n or 'decusad' in n:
            return 'opuestas'
        if 'altern' in n or 'espiral' in n:
            return 'alternas'
    return 'no especificada'


def filotaxis_equivalentes(f_prin, f_da):
    """Comprueba equivalencia semántica entre filotaxis de ficha principal y <datos_adicionales>."""
    if f_da in ('NA', 'DD'):
        return f_prin == 'no especificada' and f_da == 'NA'
    da_n = normalizar_ascii(f_da)
    if f_prin == 'opuestas':
        return 'opuest' in da_n
    if f_prin == 'alternas':
        return 'altern' in da_n
    if f_prin == 'en rosetas':
        return 'roseta' in da_n
    if f_prin == 'en fascículos':
        return 'fasciculo' in da_n
    if f_prin == 'verticiladas':
        return 'verticilad' in da_n
    return f_prin == da_n


def es_espontanea_ruderal_secundaria(notas_txt):
    """Detecta si <notas> describe crecimiento espontáneo, ruderal o en vegetación secundaria."""
    norm = normalizar_ascii(notas_txt)
    if not norm:
        return False
    kws = [
        'ruderal', 'espontane', 'vegetacion secundaria',
        'naturalizad', 'invasor', 'asilvestrad', 'maleza'
    ]
    return any(k in norm for k in kws)


def extraer_rasgos_notas(notas_txt):
    """Detecta usos y características ecológicas relevantes mencionadas en <notas>."""
    norm = normalizar_ascii(notas_txt)
    rasgos = []
    if es_espontanea_ruderal_secundaria(notas_txt):
        rasgos.append('Espontánea / Ruderal / Veg. secundaria')

    mapa = {
        'Ornamental': ['ornamental', 'jardineria'],
        'Medicinal': ['medicinal', 'medicina tradicional'],
        'Comestible / Frutal': ['comestible', 'frutal', 'alimentici', 'gastronomia'],
        'Maderable': ['maderable', 'madera', 'ebanisteria', 'carpinteria'],
        'Tóxica / Urticante': ['toxic', 'urticante', 'alergi', 'irritante'],
        'Con látex / resina': ['latex', 'resina', 'exudado'],
        'Con espinas': ['espinos', 'espinas', 'armada', 'aguijon'],
    }
    for etiqueta, kws in mapa.items():
        if any(k in norm for k in kws):
            rasgos.append(etiqueta)
    return rasgos


def analizar_xml(archivo_xml):
    """Lee el archivo XML maestro y construye el diccionario completo de métricas."""
    tree = ET.parse(archivo_xml)
    root = tree.getroot()

    fichas = root.findall('ficha')
    datos = {
        'total_declaradas': root.get('total_fichas', str(len(fichas))),
        'total_fichas': len(fichas),
        'nativa_exotica': Counter(),
        'macro_origen': Counter(),
        'frecuencia': Counter(),
        'familias': Counter(),
        'tipo_hojas': Counter(),
        'persistencia_hojas': Counter(),
        'uicn': Counter(),
        'cus': Counter(),
        'cus_por_especie': [],
        'dist_num_cus': Counter(),
        'proteccion_resumen': Counter(),
        'estatus_proteccion_detalle': Counter(),
        'fenologia_tipo': Counter(),
        'floracion_continua': 0,
        'alturas_min': [],
        'alturas_max': [],
        'rangos_altura': Counter(),
        'rasgos_notas': Counter(),
        'espontanea_ruderal_sec': 0,
        'con_sinonimos': 0,
        'total_imagenes': 0,
        'total_referencias': 0,
        # Bloque <datos_adicionales> (35 variables)
        'fichas_con_da': 0,
        'da_conteos': {tag: Counter() for tag in TAGS_DATOS_ADICIONALES},
        'da_cobertura': {tag: Counter() for tag in TAGS_DATOS_ADICIONALES},
        'da_largo_hoja': [],
        'da_largo_foliolo': [],
        'da_largo_peciolo': [],
        'da_foliolos_prim': [],
        'da_foliolos_pares_n': 0,
        'da_estrobilos': [],
        'da_rangos_estrobilos': Counter(),
        'da_particularidades_con_dato': 0,
        'da_particularidades_sin_dato': 0,
        # Comparación ficha principal vs <datos_adicionales>
        'comp_resumen': {},
        'comp_diferencias': [],  # lista completa de casos con diferencias
    }

    ejes_comp = [
        'Tipo de hoja',
        'Grupo fenológico',
        'Persistencia del follaje',
        'Filotaxis',
        'Carácter ruderal',
        'Uso medicinal',
        'Presencia de espinas',
        'Presencia de látex',
    ]
    for eje in ejes_comp:
        datos['comp_resumen'][eje] = {'evaluadas': 0, 'concordantes': 0, 'diferentes': 0}

    for ficha in fichas:
        etq = ficha.find('etiquetas_superiores')
        tax = ficha.find('taxonomia')
        dat = ficha.find('datos_caracteristicas')
        notas_elem = ficha.find('notas')
        imgs_elem = ficha.find('imagenes')
        refs_elem = ficha.find('referencias')
        da_elem = ficha.find('datos_adicionales')

        nom_cient = texto_limpio(tax.find('nombre_cientifico')) if tax is not None else ficha.get('archivo', '')
        notas_txt = texto_limpio(notas_elem)

        frec = texto_limpio(etq.find('frecuencia_abundancia')) if etq is not None else ""
        t_hoja = texto_limpio(etq.find('tipo_hojas')) if etq is not None else ""
        if frec:
            datos['frecuencia'][frec] += 1
        if t_hoja:
            datos['tipo_hojas'][t_hoja] += 1

        familia = "Sin especificar"
        origen_txt = ""
        uicn_code = "NE"
        tiene_nom = False
        tiene_cites = bool(re.search(r'\bCITES\b', notas_txt, re.IGNORECASE))
        hojas_txt = ""
        es_gimno_prin = False

        if dat is not None:
            familia = limpiar_familia(texto_limpio(dat.find('familia')))
            datos['familias'][familia] += 1

            if dat.find('sinonimos') is not None:
                datos['con_sinonimos'] += 1

            orig_elem = dat.find('origen')
            if orig_elem is None:
                orig_elem = dat.find('procedencia_geografica')
            origen_txt = texto_limpio(orig_elem)

            uicn_elem = dat.find('lista_roja_uicn')
            if uicn_elem is None:
                uicn_elem = dat.find('estatus_en_la_lista_roja_uicn')
            uicn_code = extraer_codigo_uicn(texto_limpio(uicn_elem))
            datos['uicn'][uicn_code] += 1

            if dat.find('nom_059_semarnat_2010') is not None or re.search(r'NOM-?059', notas_txt, re.IGNORECASE):
                tiene_nom = True

            cus_elem = dat.find('presencia_en_cus_metropolitanos')
            cus_lista = parsear_cus(texto_limpio(cus_elem))
            n_cus = len(cus_lista)
            datos['cus_por_especie'].append(n_cus)
            datos['dist_num_cus'][n_cus] += 1
            for cu in cus_lista:
                datos['cus'][cu] += 1

            alt_min, alt_max = extraer_altura_rango(texto_limpio(dat.find('altura')))
            if alt_max is not None:
                datos['alturas_min'].append(alt_min)
                datos['alturas_max'].append(alt_max)
                datos['rangos_altura'][clasificar_rango_altura(alt_max)] += 1

            hojas_txt = texto_limpio(dat.find('hojas'))
            pers = clasificar_persistencia_hojas(hojas_txt)
            datos['persistencia_hojas'][pers] += 1

            if dat.find('polinizacion') is not None:
                es_gimno_prin = True
                datos['fenologia_tipo']['Gimnospermas (polinización/dispersión)'] += 1
            else:
                datos['fenologia_tipo']['Angiospermas (floración/fructificación)'] += 1
                flor_txt = normalizar_ascii(texto_limpio(dat.find('floracion')))
                if 'todo el ano' in flor_txt:
                    datos['floracion_continua'] += 1

        cat_orig, macro = clasificar_origen(origen_txt, notas_txt)
        datos['nativa_exotica'][cat_orig] += 1
        datos['macro_origen'][macro] += 1

        es_uicn_amenaza = uicn_code in UICN_PROTECCION
        if es_uicn_amenaza:
            datos['estatus_proteccion_detalle']['UICN (CR, EN, VU, NT)'] += 1
        if tiene_nom:
            datos['estatus_proteccion_detalle']['NOM-059-SEMARNAT-2010'] += 1
        if tiene_cites:
            datos['estatus_proteccion_detalle']['CITES (Apéndices)'] += 1

        if es_uicn_amenaza or tiene_nom or tiene_cites:
            datos['proteccion_resumen']['Con al menos un estatus de protección'] += 1
        else:
            datos['proteccion_resumen']['Sin estatus especial (LC / DD / NE)'] += 1

        es_rud_prin = es_espontanea_ruderal_secundaria(notas_txt)
        if es_rud_prin:
            datos['espontanea_ruderal_sec'] += 1

        rasgos_notas_sp = extraer_rasgos_notas(notas_txt)
        for rasgo in rasgos_notas_sp:
            datos['rasgos_notas'][rasgo] += 1

        if imgs_elem is not None:
            datos['total_imagenes'] += len(imgs_elem.findall('imagen'))
        if refs_elem is not None:
            datos['total_referencias'] += len(refs_elem.findall('referencia'))

        # --- Análisis de <datos_adicionales> (35 variables) ---
        if da_elem is not None:
            datos['fichas_con_da'] += 1
            vals_da = {}
            for tag in TAGS_DATOS_ADICIONALES:
                val = texto_limpio(da_elem.find(tag))
                vals_da[tag] = val
                if not val:
                    datos['da_cobertura'][tag]['faltante'] += 1
                elif val == 'NA':
                    datos['da_cobertura'][tag]['NA'] += 1
                    datos['da_conteos'][tag]['NA'] += 1
                elif val == 'DD':
                    datos['da_cobertura'][tag]['DD'] += 1
                    datos['da_conteos'][tag]['DD'] += 1
                else:
                    datos['da_cobertura'][tag]['aplicable'] += 1
                    datos['da_conteos'][tag][val] += 1

            part_val = vals_da.get('particularidades_vegetativas', '')
            if part_val and normalizar_ascii(part_val) not in ('na', 'dd', 'ninguna destacada', 'ninguna'):
                datos['da_particularidades_con_dato'] += 1
            else:
                datos['da_particularidades_sin_dato'] += 1

            lh_min, lh_max = parsear_rango_da(vals_da.get('largo_hoja', ''))
            if lh_min is not None:
                datos['da_largo_hoja'].append((lh_min, lh_max))

            lf_min, lf_max = parsear_rango_da(vals_da.get('largo_foliolo', ''))
            if lf_min is not None:
                datos['da_largo_foliolo'].append((lf_min, lf_max))

            lp_min, lp_max = parsear_rango_da(vals_da.get('largo_peciolo', ''))
            if lp_min is not None:
                datos['da_largo_peciolo'].append((lp_min, lp_max))

            fol_raw = vals_da.get('foliolos_prim_numero', '')
            fn_min, fn_max = parsear_rango_da(fol_raw, multiplicar_pares=True)
            if fn_min is not None:
                datos['da_foliolos_prim'].append((fn_min, fn_max))
                if 'par' in fol_raw.lower():
                    datos['da_foliolos_pares_n'] += 1

            est_min, est_max = parsear_rango_da(vals_da.get('largo_estrobilos_fem', ''))
            if est_max is not None:
                datos['da_estrobilos'].append((est_min, est_max))
                for etq_e, cond_e in RANGOS_ESTROBILOS:
                    if cond_e(est_max):
                        datos['da_rangos_estrobilos'][etq_e] += 1
                        break

            # --- Comparación Ficha Principal vs <datos_adicionales> ---
            def registrar_comp(eje, val_prin, val_da, coincide):
                datos['comp_resumen'][eje]['evaluadas'] += 1
                if coincide:
                    datos['comp_resumen'][eje]['concordantes'] += 1
                else:
                    datos['comp_resumen'][eje]['diferentes'] += 1
                    datos['comp_diferencias'].append({
                        'dimension': eje,
                        'especie': nom_cient,
                        'principal': val_prin,
                        'datos_adicionales': val_da,
                    })

            # 1. Tipo de hoja
            tipo_prin = inferir_tipo_hoja_principal(t_hoja, hojas_txt)
            tipo_da = vals_da.get('tipo_hoja', '')
            if tipo_da:
                registrar_comp('Tipo de hoja', tipo_prin, tipo_da, tipo_prin == tipo_da)

            # 2. Grupo fenológico
            grupo_prin = 'Gimnospermas' if es_gimno_prin else 'Angiospermas'
            sup_da = vals_da.get('supergrupo', '')
            grupo_da = 'Gimnospermas' if sup_da == 'Gimnospermas' else 'Angiospermas'
            if sup_da:
                registrar_comp('Grupo fenológico', grupo_prin, grupo_da, grupo_prin == grupo_da)

            # 3. Persistencia del follaje
            pers_da = vals_da.get('persistencia_hoja', '')
            mapa_pers = {
                'Perenne / persistente': 'perenne',
                'Caducifolia': 'caduca',
                'Parcialmente caduca / variable': 'parcialmente caduca',
            }
            if pers_da:
                coincide_pers = (mapa_pers.get(pers) == pers_da)
                registrar_comp('Persistencia del follaje', pers, pers_da, coincide_pers)

            # 4. Filotaxis
            filo_prin = inferir_filotaxis_principal(t_hoja, hojas_txt)
            filo_da = vals_da.get('filotaxis', '')
            if filo_da:
                registrar_comp('Filotaxis', filo_prin, filo_da, filotaxis_equivalentes(filo_prin, filo_da))

            # 5. Carácter ruderal
            rud_prin = 'si' if es_rud_prin else 'no'
            rud_da = vals_da.get('ruderal', '')
            if rud_da in ('si', 'no'):
                registrar_comp('Carácter ruderal', f"<notas>: {rud_prin}", rud_da, rud_prin == rud_da)

            # 6. Uso medicinal
            med_prin = 'si' if 'Medicinal' in rasgos_notas_sp else 'no'
            med_da = vals_da.get('medicinal', '')
            if med_da in ('si', 'no'):
                registrar_comp('Uso medicinal', f"<notas>: {med_prin}", med_da, med_prin == med_da)

            # 7. Presencia de espinas
            txt_esp_norm = normalizar_ascii(notas_txt + ' ' + hojas_txt)
            esp_prin = 'si' if any(k in txt_esp_norm for k in ('espinos', 'espinas', 'aguijon', 'armada')) else 'no'
            esp_da = vals_da.get('espinas', '')
            if esp_da in ('si', 'no'):
                registrar_comp('Presencia de espinas', f"<notas>/<hojas>: {esp_prin}", esp_da, esp_prin == esp_da)

            # 8. Presencia de látex
            txt_lat_norm = normalizar_ascii(notas_txt)
            lat_prin = 'si' if 'latex' in txt_lat_norm else 'no'
            lat_da = vals_da.get('latex', '')
            if lat_da in ('si', 'no'):
                registrar_comp('Presencia de látex', f"<notas>: {lat_prin}", lat_da, lat_prin == lat_da)

    return datos


# ==============================================================================
# GENERACIÓN DE GRÁFICOS
# ==============================================================================

def _etiquetar_barras_horizontales(ax, bars, total, mostrar_pct=True):
    """Coloca etiquetas de conteo y porcentaje a la derecha de cada barra."""
    max_val = max((b.get_width() for b in bars), default=1)
    ax.set_xlim(0, max_val * 1.25)
    for bar in bars:
        w = bar.get_width()
        pct = (w / total * 100) if total > 0 else 0
        txt = f"{int(w)} ({pct:.1f}%)" if mostrar_pct else f"{int(w)}"
        ax.text(
            w + max_val * 0.018,
            bar.get_y() + bar.get_height() / 2,
            txt,
            va='center', ha='left', fontsize=8.8, fontweight='bold', color=COLOR_INK
        )


def _graficar_barh_top(ax, counter, total, titulo, top_n=8, color_top=OKABE_ITO[0], color_base='#7BAFD4', excluir=()):
    """Dibuja un subgráfico de barras horizontales con las categorías más frecuentes."""
    items = [(k, v) for k, v in counter.most_common() if k not in excluir]
    top = items[:top_n]
    if not top:
        ax.set_visible(False)
        return
    pares = list(reversed(top))
    labels = [p[0][:38] + ('…' if len(p[0]) > 38 else '') for p in pares]
    vals = [p[1] for p in pares]
    max_v = max(vals)
    colores = [color_top if v == max_v else color_base for v in vals]
    bars = ax.barh(labels, vals, color=colores, height=0.6)
    estilar_ejes(ax, grid_axis='x')
    ax.set_title(titulo, fontsize=10.5, fontweight='bold', color=COLOR_INK)
    _etiquetar_barras_horizontales(ax, bars, total)


def graficar_origen_y_frecuencia(datos, carpeta_imgs):
    """Gráfico 1: Panel doble con Origen (Nativa/Exótica) y Frecuencia de abundancia."""
    total = datos['total_fichas']
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    cats_orig = ['Nativa', 'Exótica']
    vals_orig = [datos['nativa_exotica'].get(c, 0) for c in cats_orig]
    colores_orig = [OKABE_ITO[2], OKABE_ITO[0]]
    bars1 = ax1.bar(cats_orig, vals_orig, color=colores_orig, width=0.52)
    estilar_ejes(ax1, grid_axis='y')
    ax1.set_ylabel('Número de especies')
    ax1.set_ylim(0, max(vals_orig + [1]) * 1.22)
    ax1.set_title('Origen biogeográfico', fontsize=11, fontweight='bold', color=COLOR_INK)
    for b in bars1:
        h = b.get_height()
        pct = (h / total * 100) if total else 0
        ax1.text(b.get_x() + b.get_width() / 2, h + max(vals_orig + [1]) * 0.03,
                 f"{int(h)}\n({pct:.1f}%)", ha='center', va='bottom', fontsize=9.5, fontweight='bold')

    items_frec = datos['frecuencia'].most_common()
    labels_frec = [k for k, _ in items_frec]
    vals_frec = [v for _, v in items_frec]
    colores_frec = [OKABE_ITO[1] if 'escasa' in l.lower() else OKABE_ITO[0] for l in labels_frec]
    bars2 = ax2.bar(labels_frec, vals_frec, color=colores_frec, width=0.52)
    estilar_ejes(ax2, grid_axis='y')
    ax2.set_ylabel('Número de especies')
    ax2.set_ylim(0, max(vals_frec + [1]) * 1.22)
    ax2.set_title('Frecuencia de abundancia en CUs', fontsize=11, fontweight='bold', color=COLOR_INK)
    for b in bars2:
        h = b.get_height()
        pct = (h / total * 100) if total else 0
        ax2.text(b.get_x() + b.get_width() / 2, h + max(vals_frec + [1]) * 0.03,
                 f"{int(h)}\n({pct:.1f}%)", ha='center', va='bottom', fontsize=9.5, fontweight='bold')

    nativas_pct = (datos['nativa_exotica'].get('Nativa', 0) / total * 100) if total else 0
    escasas_n = sum(v for k, v in datos['frecuencia'].items() if 'escasa' in k.lower())
    escasas_pct = (escasas_n / total * 100) if total else 0

    fig.suptitle(
        f"Las especies nativas representan {nativas_pct:.0f}% del catálogo y {escasas_pct:.0f}% son escasas",
        fontsize=13.5, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(
        0.04, 0.915,
        f"Distribución por origen y frecuencia de abundancia (N = {total} fichas)",
        fontsize=10, color=COLOR_SUBTLE, ha='left'
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML", fontsize=8, style='italic', color='#888888')

    plt.tight_layout(rect=[0.02, 0.04, 0.98, 0.89])
    ruta = os.path.join(carpeta_imgs, '01_origen_y_frecuencia.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_estatus_proteccion(datos, carpeta_imgs):
    """Gráfico 2: Distribución UICN y especies con estatus de protección (UICN, NOM-059, CITES)."""
    total = datos['total_fichas']
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))

    orden_uicn = ['CR', 'EN', 'VU', 'NT', 'LC', 'DD', 'NE']
    pares_uicn = [(c, datos['uicn'].get(c, 0)) for c in orden_uicn if datos['uicn'].get(c, 0) > 0]
    pares_uicn.reverse()

    cats_u = [p[0] for p in pares_uicn]
    vals_u = [p[1] for p in pares_uicn]
    colores_u = [COLOR_NEGATIVE if c in {'CR', 'EN'} else (COLOR_WARNING if c in {'VU', 'NT'} else COLOR_MUTE) for c in cats_u]

    bars1 = ax1.barh(cats_u, vals_u, color=colores_u, height=0.6)
    estilar_ejes(ax1, grid_axis='x')
    ax1.set_xlabel('Número de especies')
    ax1.set_title('Categorías de Lista Roja UICN', fontsize=11, fontweight='bold', color=COLOR_INK)
    _etiquetar_barras_horizontales(ax1, bars1, total)

    inst_labels = ['CITES (Apéndices)', 'UICN (CR, EN, VU, NT)', 'NOM-059-SEMARNAT-2010']
    inst_vals = [datos['estatus_proteccion_detalle'].get(k, 0) for k in inst_labels]
    pares_inst = sorted(zip(inst_labels, inst_vals), key=lambda x: x[1])
    lbl_i = [p[0] for p in pares_inst]
    val_i = [p[1] for p in pares_inst]
    colores_i = [OKABE_ITO[0], OKABE_ITO[2], OKABE_ITO[3]]

    bars2 = ax2.barh(lbl_i, val_i, color=colores_i[:len(lbl_i)], height=0.52)
    estilar_ejes(ax2, grid_axis='x')
    ax2.set_xlabel('Número de especies')
    ax2.set_title('Menciones por instrumento de protección', fontsize=11, fontweight='bold', color=COLOR_INK)
    _etiquetar_barras_horizontales(ax2, bars2, total)

    n_prot = datos['proteccion_resumen'].get('Con al menos un estatus de protección', 0)
    pct_prot = (n_prot / total * 100) if total else 0
    fig.suptitle(
        f"{n_prot} especies ({pct_prot:.1f}%) registran algún estatus de protección o regulación",
        fontsize=13.5, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(
        0.04, 0.915,
        "Desglose por categoría UICN e instrumento normativo (una especie puede figurar en más de un instrumento)",
        fontsize=10, color=COLOR_SUBTLE, ha='left'
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML", fontsize=8, style='italic', color='#888888')

    plt.tight_layout(rect=[0.02, 0.04, 0.98, 0.89])
    ruta = os.path.join(carpeta_imgs, '02_estatus_proteccion.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_especies_por_cu(datos, carpeta_imgs):
    """Gráfico 3: Riqueza de especies por Centro Universitario metropolitano."""
    total = datos['total_fichas']
    pares = [(cu, datos['cus'].get(cu, 0)) for cu in CUS_METROPOLITANOS]
    pares.sort(key=lambda x: x[1])

    cus = [p[0] for p in pares]
    vals = [p[1] for p in pares]
    max_v = max(vals) if vals else 0
    colores = [OKABE_ITO[0] if v == max_v else '#7BAFD4' for v in vals]

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    bars = ax.barh(cus, vals, color=colores, height=0.62)
    estilar_ejes(ax, grid_axis='x')
    ax.set_xlabel('Número de especies registradas')
    _etiquetar_barras_horizontales(ax, bars, total)

    top_cu, top_n = pares[-1]
    top_pct = (top_n / total * 100) if total else 0
    agregar_titulo_y_fuente(
        fig, ax,
        f"{top_cu} concentra la mayor riqueza con {top_n} especies ({top_pct:.1f}% del catálogo)",
        f"Número de especies registradas por Centro Universitario metropolitano (N = {total} fichas)"
    )
    plt.tight_layout(rect=[0.01, 0.04, 0.99, 0.95])

    ruta = os.path.join(carpeta_imgs, '03_especies_por_cu.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_histograma_cus_por_especie(datos, carpeta_imgs):
    """Gráfico 4: Histograma de frecuencia por número de Centros Universitarios por especie."""
    total = datos['total_fichas']
    inicio = 0 if datos['dist_num_cus'].get(0, 0) > 0 else 1
    xs = list(range(inicio, len(CUS_METROPOLITANOS) + 1))
    vals = [datos['dist_num_cus'].get(k, 0) for k in xs]
    etiquetas = [f"{k} CU" if k == 1 else f"{k} CUs" for k in xs]

    max_v = max(vals) if vals else 0
    colores = [OKABE_ITO[0] if v == max_v and v > 0 else '#7BAFD4' for v in vals]

    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    bars = ax.bar(etiquetas, vals, color=colores, width=0.58)
    estilar_ejes(ax, grid_axis='y')
    ax.set_xlabel('Número de Centros Universitarios donde se registra la especie')
    ax.set_ylabel('Número de especies')
    ax.set_ylim(0, max(vals + [1]) * 1.24)

    for b in bars:
        h = b.get_height()
        pct = (h / total * 100) if total else 0
        ax.text(
            b.get_x() + b.get_width() / 2,
            h + max(vals + [1]) * 0.025,
            f"{int(h)}\n({pct:.1f}%)",
            ha='center', va='bottom', fontsize=8.8, fontweight='bold', color=COLOR_INK
        )

    prom = np.mean(datos['cus_por_especie']) if datos['cus_por_especie'] else 0.0
    todos_cus_n = datos['dist_num_cus'].get(len(CUS_METROPOLITANOS), 0)
    todos_cus_pct = (todos_cus_n / total * 100) if total else 0
    un_cu_n = datos['dist_num_cus'].get(1, 0)
    un_cu_pct = (un_cu_n / total * 100) if total else 0

    agregar_titulo_y_fuente(
        fig, ax,
        f"{un_cu_n} especies ({un_cu_pct:.1f}%) aparecen en 1 solo CU y {todos_cus_n} ({todos_cus_pct:.1f}%) en los 8 CUs",
        f"Distribución de especies según amplitud de presencia en CUs (promedio: {prom:.2f} CUs/especie; N = {total})"
    )
    plt.tight_layout(rect=[0.01, 0.04, 0.99, 0.95])

    ruta = os.path.join(carpeta_imgs, '04_histograma_cus_por_especie.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_familias_top(datos, carpeta_imgs, top_n=12):
    """Gráfico 5: Top N familias botánicas con mayor número de especies."""
    total = datos['total_fichas']
    orden = datos['familias'].most_common()
    top = orden[:top_n]
    otras = sum(v for _, v in orden[top_n:])
    pares = list(reversed(top))
    if otras > 0:
        pares.insert(0, (f"Otras ({len(orden) - top_n} familias)", otras))

    fams = [p[0] for p in pares]
    vals = [p[1] for p in pares]
    max_fam_val = max((v for f, v in top), default=0)
    colores = [
        COLOR_MUTE if f.startswith("Otras (") else (OKABE_ITO[0] if v == max_fam_val else '#6BAED6')
        for f, v in pares
    ]

    fig, ax = plt.subplots(figsize=(9.5, max(5.0, len(pares) * 0.42)))
    bars = ax.barh(fams, vals, color=colores, height=0.65)
    estilar_ejes(ax, grid_axis='x')
    ax.set_xlabel('Número de especies')
    _etiquetar_barras_horizontales(ax, bars, total)

    top1_fam, top1_n = orden[0] if orden else ("N/A", 0)
    top3_sum = sum(v for _, v in orden[:3])
    top3_pct = (top3_sum / total * 100) if total else 0
    agregar_titulo_y_fuente(
        fig, ax,
        f"{top1_fam} lidera con {top1_n} especies; las 3 primeras familias reúnen {top3_pct:.1f}%",
        f"Distribución por familia botánica (Top {min(top_n, len(orden))} de {len(orden)} familias; N = {total})"
    )
    plt.tight_layout(rect=[0.01, 0.04, 0.99, 0.95])

    ruta = os.path.join(carpeta_imgs, '05_especies_por_familia.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_tipo_hojas(datos, carpeta_imgs):
    """Gráfico 6: Especies según su tipo de hoja y persistencia foliar."""
    total = datos['total_fichas']
    orden_hojas = datos['tipo_hojas'].most_common()
    top = orden_hojas[:8]
    otros = sum(v for _, v in orden_hojas[8:])
    pares = list(reversed(top))
    if otros > 0:
        pares.insert(0, ("Otros tipos", otros))

    labels = [p[0] for p in pares]
    vals = [p[1] for p in pares]
    max_v = max((v for _, v in top), default=0)
    colores = [
        COLOR_MUTE if l == "Otros tipos" else (OKABE_ITO[2] if v == max_v else '#66C2A5')
        for l, v in pares
    ]

    fig, ax = plt.subplots(figsize=(10, max(4.8, len(pares) * 0.48)))
    bars = ax.barh(labels, vals, color=colores, height=0.62)
    estilar_ejes(ax, grid_axis='x')
    ax.set_xlabel('Número de especies')
    _etiquetar_barras_horizontales(ax, bars, total)

    top_h, top_hn = orden_hojas[0] if orden_hojas else ("N/A", 0)
    top_hpct = (top_hn / total * 100) if total else 0
    agregar_titulo_y_fuente(
        fig, ax,
        f"'{top_h}' predomina con {top_hn} especies ({top_hpct:.1f}%)",
        f"Clasificación morfológica y filotaxis según <tipo_hojas> (N = {total} fichas)"
    )
    plt.tight_layout(rect=[0.01, 0.04, 0.99, 0.95])

    ruta = os.path.join(carpeta_imgs, '06_tipo_hojas.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_distribucion_alturas(datos, carpeta_imgs):
    """Gráfico 7: Distribución de especies por rangos de altura máxima reportada."""
    total_alt = len(datos['alturas_max'])
    if total_alt == 0:
        return None

    etiquetas = [etq for etq, _ in RANGOS_ALTURA]
    vals = [datos['rangos_altura'].get(etq, 0) for etq in etiquetas]
    max_v = max(vals) if vals else 0
    colores = [OKABE_ITO[0] if v == max_v and v > 0 else '#7BAFD4' for v in vals]

    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    bars = ax.bar(etiquetas, vals, color=colores, width=0.58)
    estilar_ejes(ax, grid_axis='y')
    ax.set_xlabel('Rango de altura máxima reportada (m)')
    ax.set_ylabel('Número de especies')
    ax.set_ylim(0, max(vals + [1]) * 1.24)

    for b in bars:
        h = b.get_height()
        pct = (h / total_alt * 100) if total_alt else 0
        ax.text(
            b.get_x() + b.get_width() / 2,
            h + max(vals + [1]) * 0.025,
            f"{int(h)}\n({pct:.1f}%)",
            ha='center', va='bottom', fontsize=8.8, fontweight='bold', color=COLOR_INK
        )

    mediana = np.median(datos['alturas_max'])
    moda_etq = etiquetas[vals.index(max_v)] if max_v > 0 else "N/A"
    moda_pct = (max_v / total_alt * 100) if total_alt else 0

    agregar_titulo_y_fuente(
        fig, ax,
        f"El rango '{moda_etq}' concentra más especies ({max_v}, {moda_pct:.1f}%)",
        f"Distribución de altura máxima estimada (mediana: {mediana:.1f} m; n = {total_alt} fichas con dato)"
    )
    plt.tight_layout(rect=[0.01, 0.04, 0.99, 0.95])

    ruta = os.path.join(carpeta_imgs, '07_distribucion_alturas.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_usos_y_rasgos(datos, carpeta_imgs):
    """Gráfico 8: Rasgos ecológicos (incluyendo ruderal/espontánea) y usos documentados en <notas>."""
    total = datos['total_fichas']
    pares = list(reversed(datos['rasgos_notas'].most_common()))
    if not pares:
        return None

    labels = [p[0] for p in pares]
    vals = [p[1] for p in pares]
    colores = []
    for l, v in pares:
        if 'Tóxica' in l:
            colores.append(COLOR_NEGATIVE)
        elif 'Espontánea' in l:
            colores.append(OKABE_ITO[2])
        elif v == max(vals):
            colores.append(OKABE_ITO[0])
        else:
            colores.append('#7BAFD4')

    fig, ax = plt.subplots(figsize=(9.5, max(4.4, len(pares) * 0.52)))
    bars = ax.barh(labels, vals, color=colores, height=0.6)
    estilar_ejes(ax, grid_axis='x')
    ax.set_xlabel('Número de especies que lo mencionan en <notas>')
    _etiquetar_barras_horizontales(ax, bars, total)

    top_r, top_rn = datos['rasgos_notas'].most_common(1)[0]
    agregar_titulo_y_fuente(
        fig, ax,
        f"El rasgo '{top_r}' aparece en {top_rn} fichas ({top_rn / total * 100:.1f}%)",
        f"Usos y características ecológicas extraídas de <notas> (N = {total} fichas)"
    )
    plt.tight_layout(rect=[0.01, 0.04, 0.99, 0.95])

    ruta = os.path.join(carpeta_imgs, '08_usos_y_rasgos.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


# ==============================================================================
# GRÁFICOS DE <datos_adicionales> (35 VARIABLES) Y COMPARACIÓN
# ==============================================================================

def graficar_da_supergrupo_y_rasgos(datos, carpeta_imgs):
    """Gráfico 9: Supergrupos taxonómicos y rasgos binarios ecológicos/defensivos."""
    n_da = datos['fichas_con_da']
    if n_da == 0:
        return None
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.2))

    _graficar_barh_top(
        ax1, datos['da_conteos']['supergrupo'], n_da,
        'Grandes grupos taxonómicos (<supergrupo>)', top_n=10,
        color_top=OKABE_ITO[0], color_base='#7BAFD4', excluir=('NA', 'DD')
    )

    bin_tags = [
        ('madera_tallo', 'Tallo lignificado'),
        ('medicinal', 'Uso medicinal'),
        ('espinas', 'Espinas (general)'),
        ('latex', 'Presencia de látex'),
        ('raices_adventicias', 'Raíces adventicias'),
        ('espinas_solitarias', 'Espinas solitarias'),
        ('roseta_apical', 'Roseta apical'),
        ('ruderal', 'Carácter ruderal'),
        ('espinas_pareadas', 'Espinas pareadas'),
    ]
    pares_b = [(lbl, datos['da_conteos'][t].get('si', 0)) for t, lbl in bin_tags]
    pares_b.sort(key=lambda x: x[1])
    lbls_b = [p[0] for p in pares_b]
    vals_b = [p[1] for p in pares_b]
    cols_b = [OKABE_ITO[2] if v == max(vals_b) else '#66C2A5' for v in vals_b]
    bars2 = ax2.barh(lbls_b, vals_b, color=cols_b, height=0.6)
    estilar_ejes(ax2, grid_axis='x')
    ax2.set_title('Prevalencia de rasgos binarios ("si")', fontsize=10.5, fontweight='bold', color=COLOR_INK)
    _etiquetar_barras_horizontales(ax2, bars2, n_da)

    top_sg, top_sgn = datos['da_conteos']['supergrupo'].most_common(1)[0]
    fig.suptitle(
        f"{top_sg} domina el catálogo ({top_sgn}/{n_da}, {top_sgn / n_da * 100:.1f}%)",
        fontsize=13, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(
        0.04, 0.915,
        f"Distribución por clado y rasgos binarios en <datos_adicionales> (N = {n_da} fichas)",
        fontsize=9.8, color=COLOR_SUBTLE, ha='left'
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML (<datos_adicionales>)", fontsize=8, style='italic', color='#888888')
    plt.tight_layout(rect=[0.02, 0.04, 0.98, 0.89])

    ruta = os.path.join(carpeta_imgs, '09_da_supergrupo_y_rasgos.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_da_arquitectura_y_espinas(datos, carpeta_imgs):
    """Gráfico 10: Ramificación del tallo, suculencia y detalle de espinas."""
    n_da = datos['fichas_con_da']
    if n_da == 0:
        return None
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))

    _graficar_barh_top(
        ax1, datos['da_conteos']['ramificacion_tallo'], n_da,
        'Patrón de ramificación (<ramificacion_tallo>)', top_n=6,
        color_top=OKABE_ITO[0], color_base='#7BAFD4', excluir=('NA', 'DD')
    )
    _graficar_barh_top(
        ax2, datos['da_conteos']['suculencia'], n_da,
        'Suculencia (<suculencia>)', top_n=8,
        color_top=OKABE_ITO[1], color_base='#F2B866', excluir=('NA', 'DD')
    )

    fig.suptitle(
        "Arquitectura del tallo y suculencia en el arbolado metropolitano",
        fontsize=13, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML (<datos_adicionales>)", fontsize=8, style='italic', color='#888888')
    plt.tight_layout(rect=[0.02, 0.04, 0.98, 0.90])

    ruta = os.path.join(carpeta_imgs, '10_da_arquitectura_y_espinas.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_da_morfologia_foliar_basica(datos, carpeta_imgs):
    """Gráfico 11: Tipo/subtipo de hoja, filotaxis, pecíolo y textura del envés."""
    n_da = datos['fichas_con_da']
    if n_da == 0:
        return None
    fig, axes = plt.subplots(2, 2, figsize=(14, 8.8))

    _graficar_barh_top(
        axes[0, 0], datos['da_conteos']['subtipo_hoja'], n_da,
        'Subtipo foliar (<subtipo_hoja>, excl. NA)', top_n=10,
        color_top=OKABE_ITO[2], color_base='#66C2A5', excluir=('NA', 'DD')
    )
    _graficar_barh_top(
        axes[0, 1], datos['da_conteos']['filotaxis'], n_da,
        'Filotaxis (<filotaxis>)', top_n=8,
        color_top=OKABE_ITO[0], color_base='#7BAFD4', excluir=('DD',)
    )
    _graficar_barh_top(
        axes[1, 0], datos['da_conteos']['textura_enves'], n_da,
        'Textura del envés (<textura_enves>)', top_n=6,
        color_top=OKABE_ITO[4], color_base='#D9A7C7', excluir=('DD',)
    )
    _graficar_barh_top(
        axes[1, 1], datos['da_conteos']['persistencia_hoja'], n_da,
        'Persistencia foliar (<persistencia_hoja>)', top_n=6,
        color_top=OKABE_ITO[1], color_base='#F2B866', excluir=('DD',)
    )

    fig.suptitle(
        "Morfología foliar básica, filotaxis y textura abaxial (<datos_adicionales>)",
        fontsize=13.5, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML (<datos_adicionales>)", fontsize=8, style='italic', color='#888888')
    plt.tight_layout(rect=[0.02, 0.03, 0.98, 0.94])

    ruta = os.path.join(carpeta_imgs, '11_da_morfologia_foliar_basica.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_da_forma_base_apice(datos, carpeta_imgs):
    """Gráfico 12: Top estados en forma de hoja, forma de folíolo, base y ápice."""
    n_da = datos['fichas_con_da']
    if n_da == 0:
        return None
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.0))

    _graficar_barh_top(
        axes[0, 0], datos['da_conteos']['forma_hoja'], n_da,
        'Top formas de hoja (<forma_hoja>)', top_n=8,
        color_top=OKABE_ITO[0], color_base='#7BAFD4', excluir=('NA', 'DD')
    )
    _graficar_barh_top(
        axes[0, 1], datos['da_conteos']['forma_foliolo'], n_da,
        'Top formas de folíolo (<forma_foliolo>, excl. NA)', top_n=8,
        color_top=OKABE_ITO[2], color_base='#66C2A5', excluir=('NA', 'DD')
    )
    _graficar_barh_top(
        axes[1, 0], datos['da_conteos']['base_hoja'], n_da,
        'Top formas de base foliar (<base_hoja>)', top_n=8,
        color_top=OKABE_ITO[1], color_base='#F2B866', excluir=('NA', 'DD')
    )
    _graficar_barh_top(
        axes[1, 1], datos['da_conteos']['apice_hoja'], n_da,
        'Top formas de ápice foliar (<apice_hoja>)', top_n=8,
        color_top=OKABE_ITO[4], color_base='#D9A7C7', excluir=('NA', 'DD')
    )

    fig.suptitle(
        "Geometría foliar: contorno de hoja, folíolo, base y ápice",
        fontsize=13.5, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML (<datos_adicionales>)", fontsize=8, style='italic', color='#888888')
    plt.tight_layout(rect=[0.02, 0.03, 0.98, 0.94])

    ruta = os.path.join(carpeta_imgs, '12_da_forma_base_apice.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_da_dimensiones_foliares(datos, carpeta_imgs):
    """Gráfico 13: Distribución de longitudes (hoja, folíolo y pecíolo en cm)."""
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.8))

    series = [
        (axes[0], [x[1] for x in datos['da_largo_hoja']], 'Largo máx. de hoja (cm)', OKABE_ITO[0]),
        (axes[1], [x[1] for x in datos['da_largo_foliolo']], 'Largo máx. de folíolo (cm)', OKABE_ITO[2]),
        (axes[2], [x[1] for x in datos['da_largo_peciolo']], 'Largo máx. de pecíolo (cm)', OKABE_ITO[1]),
    ]
    for ax, vals, titulo, col in series:
        if not vals:
            ax.set_visible(False)
            continue
        ax.hist(vals, bins=15, color=col, edgecolor='#FFFFFF', alpha=0.88)
        med = np.median(vals)
        ax.axvline(med, color=COLOR_INK, linestyle='--', linewidth=1.3, label=f'Mediana: {med:.1f} cm')
        estilar_ejes(ax, grid_axis='y')
        ax.set_title(f"{titulo}\n(n = {len(vals)})", fontsize=10.5, fontweight='bold', color=COLOR_INK)
        ax.set_xlabel('cm')
        ax.set_ylabel('Frecuencia')
        ax.legend(frameon=False, fontsize=8.5)

    fig.suptitle(
        "Distribución de dimensiones métricas foliares y peciolares",
        fontsize=13, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML (<datos_adicionales>)", fontsize=8, style='italic', color='#888888')
    plt.tight_layout(rect=[0.02, 0.04, 0.98, 0.90])

    ruta = os.path.join(carpeta_imgs, '13_da_dimensiones_foliares.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_da_sistema_y_biologia_floral(datos, carpeta_imgs):
    """Gráfico 14: Sistema sexual, sexualidad floral, simetría y perianto."""
    n_da = datos['fichas_con_da']
    if n_da == 0:
        return None
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.2))

    _graficar_barh_top(
        axes[0, 0], datos['da_conteos']['sistema_sexual'], n_da,
        'Sistema sexual (<sistema_sexual>)', top_n=6,
        color_top=OKABE_ITO[0], color_base='#7BAFD4', excluir=('DD',)
    )
    _graficar_barh_top(
        axes[0, 1], datos['da_conteos']['sexualidad_floral'], n_da,
        'Sexualidad floral (<sexualidad_floral>)', top_n=6,
        color_top=OKABE_ITO[2], color_base='#66C2A5', excluir=('DD',)
    )
    _graficar_barh_top(
        axes[1, 0], datos['da_conteos']['simetria_floral'], n_da,
        'Simetría floral (<simetria_floral>)', top_n=6,
        color_top=OKABE_ITO[1], color_base='#F2B866', excluir=('DD',)
    )
    _graficar_barh_top(
        axes[1, 1], datos['da_conteos']['perianto'], n_da,
        'Desarrollo del perianto (<perianto>)', top_n=5,
        color_top=OKABE_ITO[4], color_base='#D9A7C7', excluir=('DD',)
    )

    fig.suptitle(
        "Biología sexual y morfología floral (<datos_adicionales>)",
        fontsize=13.5, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML (<datos_adicionales>)", fontsize=8, style='italic', color='#888888')
    plt.tight_layout(rect=[0.02, 0.03, 0.98, 0.94])

    ruta = os.path.join(carpeta_imgs, '14_da_sistema_y_biologia_floral.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_da_margen_inflorescencias_frutos(datos, carpeta_imgs):
    """Gráfico 15: Top márgenes foliares, inflorescencias y tipos de fruto."""
    n_da = datos['fichas_con_da']
    if n_da == 0:
        return None
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.4))

    _graficar_barh_top(
        axes[0], datos['da_conteos']['margen_hoja'], n_da,
        'Top márgenes (<margen_hoja>)', top_n=8,
        color_top=OKABE_ITO[0], color_base='#7BAFD4', excluir=('NA', 'DD')
    )
    _graficar_barh_top(
        axes[1], datos['da_conteos']['inflorescencia'], n_da,
        'Top inflorescencias (<inflorescencia>)', top_n=8,
        color_top=OKABE_ITO[2], color_base='#66C2A5', excluir=('NA', 'DD')
    )
    _graficar_barh_top(
        axes[2], datos['da_conteos']['fruto'], n_da,
        'Top tipos de fruto (<fruto>)', top_n=8,
        color_top=OKABE_ITO[1], color_base='#F2B866', excluir=('NA', 'DD')
    )

    fig.suptitle(
        "Márgenes foliares, inflorescencias y frutos predominantes",
        fontsize=13.5, fontweight='bold', color=COLOR_INK, x=0.04, ha='left', y=0.98
    )
    fig.text(0.04, 0.01, "Fuente: Fichas_XML (<datos_adicionales>)", fontsize=8, style='italic', color='#888888')
    plt.tight_layout(rect=[0.02, 0.04, 0.98, 0.90])

    ruta = os.path.join(carpeta_imgs, '15_da_margen_inflorescencias_frutos.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


def graficar_comparacion_ficha_vs_da(datos, carpeta_imgs):
    """Gráfico 16: Concordancia entre ficha principal y <datos_adicionales>."""
    res = datos['comp_resumen']
    ejes = [e for e, v in res.items() if v['evaluadas'] > 0]
    if not ejes:
        return None

    ejes_ord = sorted(ejes, key=lambda e: (res[e]['concordantes'] / res[e]['evaluadas']))
    conc_pct = [res[e]['concordantes'] / res[e]['evaluadas'] * 100 for e in ejes_ord]
    diff_pct = [res[e]['diferentes'] / res[e]['evaluadas'] * 100 for e in ejes_ord]

    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    y = np.arange(len(ejes_ord))
    ax.barh(y, conc_pct, color=COLOR_POSITIVE, height=0.6, label='Concordante')
    ax.barh(y, diff_pct, left=conc_pct, color=COLOR_NEGATIVE, height=0.6, label='Con diferencia / enriquecimiento')

    ax.set_yticks(y)
    ax.set_yticklabels(ejes_ord)
    ax.set_xlim(0, 108)
    ax.set_xlabel('Porcentaje de fichas evaluadas (%)')
    estilar_ejes(ax, grid_axis='x')
    ax.legend(loc='lower right', frameon=True, facecolor='#FFFFFF', edgecolor=COLOR_SPINE, fontsize=9)

    for idx, e in enumerate(ejes_ord):
        c_n = res[e]['concordantes']
        d_n = res[e]['diferentes']
        tot_e = res[e]['evaluadas']
        ax.text(101.2, idx, f"{c_n}/{tot_e} ({d_n} dif.)", va='center', ha='left', fontsize=8.5, fontweight='bold', color=COLOR_INK)

    agregar_titulo_y_fuente(
        fig, ax,
        "Concordancia entre la ficha descriptiva principal y <datos_adicionales>",
        "Comparación directa de atributos homólogos en 8 dimensiones"
    )
    plt.tight_layout(rect=[0.01, 0.04, 0.96, 0.95])

    ruta = os.path.join(carpeta_imgs, '16_comparacion_ficha_vs_datos_adicionales.png')
    fig.savefig(ruta, dpi=200, bbox_inches='tight')
    plt.close(fig)
    return os.path.basename(ruta)


# ==============================================================================
# GENERACIÓN DEL REPORTE MARKDOWN
# ==============================================================================

def generar_reporte_md(datos, archivo_xml, archivo_md_salida, imgs_rel_dir):
    """Ensambla el reporte Markdown completo integrando tablas y gráficos."""
    total = datos['total_fichas']
    n_da = datos['fichas_con_da']
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M")

    def pct(n, base=total):
        return f"{(n / base * 100):.1f}%" if base > 0 else "0.0%"

    def img_md(nombre_img, alt):
        if not nombre_img:
            return ""
        ruta_rel = os.path.join(imgs_rel_dir, nombre_img).replace('\\', '/') if imgs_rel_dir != '.' else nombre_img
        return f"![{alt}]({ruta_rel})"

    def resumen_cat(tag, top_k=6):
        c = datos['da_conteos'][tag]
        if not c:
            return "Sin registros"
        pares = c.most_common(top_k)
        txt = ", ".join(f"{k}: {v} ({pct(v, n_da)})" for k, v in pares)
        if len(c) > top_k:
            txt += f", *(total: {len(c)} variantes)*"
        return txt

    nativas_n = datos['nativa_exotica'].get('Nativa', 0)
    exoticas_n = datos['nativa_exotica'].get('Exótica', 0)
    prot_n = datos['proteccion_resumen'].get('Con al menos un estatus de protección', 0)
    ruderal_n = datos['espontanea_ruderal_sec']
    cus_prom = np.mean(datos['cus_por_especie']) if datos['cus_por_especie'] else 0.0
    alt_med = np.median(datos['alturas_max']) if datos['alturas_max'] else 0.0
    alt_min_global = min(datos['alturas_min']) if datos['alturas_min'] else 0.0
    alt_max_global = max(datos['alturas_max']) if datos['alturas_max'] else 0.0

    carpeta_imgs = os.path.join(os.path.dirname(os.path.abspath(archivo_md_salida)), imgs_rel_dir)
    os.makedirs(carpeta_imgs, exist_ok=True)
    configurar_estilo_graficos()

    g1 = graficar_origen_y_frecuencia(datos, carpeta_imgs)
    g2 = graficar_estatus_proteccion(datos, carpeta_imgs)
    g3 = graficar_especies_por_cu(datos, carpeta_imgs)
    g4 = graficar_histograma_cus_por_especie(datos, carpeta_imgs)
    g5 = graficar_familias_top(datos, carpeta_imgs)
    g6 = graficar_tipo_hojas(datos, carpeta_imgs)
    g7 = graficar_distribucion_alturas(datos, carpeta_imgs)
    g8 = graficar_usos_y_rasgos(datos, carpeta_imgs)
    g9 = graficar_da_supergrupo_y_rasgos(datos, carpeta_imgs)
    g10 = graficar_da_arquitectura_y_espinas(datos, carpeta_imgs)
    g11 = graficar_da_morfologia_foliar_basica(datos, carpeta_imgs)
    g12 = graficar_da_forma_base_apice(datos, carpeta_imgs)
    g13 = graficar_da_dimensiones_foliares(datos, carpeta_imgs)
    g14 = graficar_da_sistema_y_biologia_floral(datos, carpeta_imgs)
    g15 = graficar_da_margen_inflorescencias_frutos(datos, carpeta_imgs)
    g16 = graficar_comparacion_ficha_vs_da(datos, carpeta_imgs)

    lineas = [
        "# Reporte Estadístico del Catálogo de Arbolado",
        "",
        f"Análisis automático generado a partir de `{archivo_xml}` el **{fecha}**.",
        "",
        "## 1. Indicadores Generales del Catálogo",
        "",
        "El catálogo consolida la información taxonómica, morfológica, biogeográfica y de conservación de las especies arbóreas y arborescentes registradas en los Centros Universitarios metropolitanos.",
        "",
        "| Indicador | Valor | Proporción / Detalle |",
        "| :--- | :---: | :--- |",
        f"| Total de fichas procesadas (`total_fichas`: {datos['total_declaradas']}) | **{total}** | 100.0% del archivo |",
        f"| Fichas con bloque `<datos_adicionales>` | **{n_da}** | {pct(n_da)} |",
        f"| Familias botánicas representadas | **{len(datos['familias'])}** | Promedio de {total / max(len(datos['familias']), 1):.1f} especies/familia |",
        f"| Especies nativas (México / Neotrópico) | **{nativas_n}** | {pct(nativas_n)} |",
        f"| Especies exóticas / introducidas | **{exoticas_n}** | {pct(exoticas_n)} |",
        f"| Con algún estatus de protección (UICN ≠ LC/DD, NOM-059 o CITES) | **{prot_n}** | {pct(prot_n)} |",
        f"| De crecimiento espontáneo, ruderal o en vegetación secundaria | **{ruderal_n}** | {pct(ruderal_n)} |",
        f"| Promedio de CUs metropolitanos por especie | **{cus_prom:.2f}** | Rango: 1 a {len(CUS_METROPOLITANOS)} CUs |",
        f"| Mediana de altura máxima estimada | **{alt_med:.1f} m** | Rango global: {alt_min_global:.1f}–{alt_max_global:.1f} m ({len(datos['alturas_max'])} fichas) |",
        "",
        "## 2. Origen Biogeográfico y Frecuencia de Abundancia",
        "",
        "La clasificación biogeográfica distingue entre especies nativas de México o del Neotrópico y especies exóticas introducidas desde otros continentes o regiones, contrastando esta composición con su frecuencia observada en campo.",
        "",
        img_md(g1, "Origen biogeográfico y frecuencia de abundancia"),
        "",
        "| Macro-región de origen | Especies | % del total |",
        "| :--- | :---: | :---: |",
    ]

    for reg, cnt in datos['macro_origen'].most_common():
        lineas.append(f"| {reg} | {cnt} | {pct(cnt)} |")

    lineas.extend([
        "",
        "## 3. Estatus de Protección y Conservación",
        "",
        "Se consolidaron los registros de la Lista Roja de la UICN, la norma mexicana NOM-059-SEMARNAT-2010 (campo dedicado y menciones en `<notas>`) y los Apéndices de CITES.",
        "",
        img_md(g2, "Estatus de protección UICN, NOM-059 y CITES"),
        "",
        "| Categoría / Instrumento | Especies | % del total |",
        "| :--- | :---: | :---: |",
    ])
    for cat in ['CR', 'EN', 'VU', 'NT', 'LC', 'DD', 'NE']:
        if datos['uicn'].get(cat, 0) > 0:
            c_n = datos['uicn'][cat]
            lineas.append(f"| Lista Roja UICN: `{cat}` | {c_n} | {pct(c_n)} |")
    for inst, cnt in datos['estatus_proteccion_detalle'].most_common():
        lineas.append(f"| {inst} | {cnt} | {pct(cnt)} |")

    lineas.extend([
        "",
        "## 4. Distribución de Especies por Centro Universitario (CU)",
        "",
        "Las menciones globales (`todos` y `todos excepto ...`) fueron expandidas a cada uno de los 8 Centros Universitarios metropolitanos para contabilizar la riqueza real presente en cada campus y evaluar la amplitud de distribución de las especies.",
        "",
        img_md(g3, "Especies registradas por Centro Universitario"),
        "",
        "| Centro Universitario | Especies registradas | % del catálogo |",
        "| :--- | :---: | :---: |",
    ])
    for cu, cnt in sorted(datos['cus'].items(), key=lambda x: (-x[1], x[0])):
        lineas.append(f"| {cu} | {cnt} | {pct(cnt)} |")

    lineas.extend([
        "",
        "### 4.1. Histograma por número de Centros Universitarios por especie",
        "",
        img_md(g4, "Histograma de especies por número de Centros Universitarios"),
        "",
        "| Número de CUs | Especies | % del catálogo |",
        "| :---: | :---: | :---: |",
    ])
    inicio_cu = 0 if datos['dist_num_cus'].get(0, 0) > 0 else 1
    for k in range(inicio_cu, len(CUS_METROPOLITANOS) + 1):
        cnt = datos['dist_num_cus'].get(k, 0)
        etq_cu = f"{k} CU" if k == 1 else f"{k} CUs"
        lineas.append(f"| {etq_cu} | {cnt} | {pct(cnt)} |")

    lineas.extend([
        "",
        "## 5. Riqueza Taxonómica por Familia Botánica",
        "",
        "El gráfico muestra las familias con mayor número de especies registradas en el catálogo tras normalizar subfamilias entre paréntesis.",
        "",
        img_md(g5, "Especies por familia botánica"),
        "",
        "| Familia botánica | Especies | % del catálogo |",
        "| :--- | :---: | :---: |",
    ])
    for fam, cnt in datos['familias'].most_common():
        lineas.append(f"| {fam} | {cnt} | {pct(cnt)} |")

    lineas.extend([
        "",
        "## 6. Morfología Foliar y Persistencia de Follaje",
        "",
        "La clasificación foliar combina el descriptor estandarizado `<tipo_hojas>` con el análisis de persistencia (perenne frente a caducifolia) extraído de `<hojas>`.",
        "",
        img_md(g6, "Distribución por tipo de hoja"),
        "",
        "| Persistencia del follaje | Especies | % del catálogo |",
        "| :--- | :---: | :---: |",
    ])
    for pers, cnt in datos['persistencia_hojas'].most_common():
        lineas.append(f"| {pers} | {cnt} | {pct(cnt)} |")

    lineas.extend([
        "",
        "## 7. Distribución por Rangos de Altura",
        "",
        "Las especies se agrupan según la altura máxima reportada en `<altura>` para ilustrar la estructura vertical del arbolado universitario.",
        "",
    ])
    if g7:
        lineas.append(img_md(g7, "Distribución de rangos de altura máxima"))
        lineas.append("")
    lineas.extend([
        "| Rango de altura máxima | Especies | % con dato |",
        "| :--- | :---: | :---: |",
    ])
    base_alt = len(datos['alturas_max'])
    for etq_r, _ in RANGOS_ALTURA:
        cnt = datos['rangos_altura'].get(etq_r, 0)
        lineas.append(f"| {etq_r} | {cnt} | {pct(cnt, base_alt)} |")

    lineas.extend([
        "",
        "## 8. Usos, Rasgos Ecológicos y Completitud de Datos",
        "",
        "Además de los atributos principales, el análisis de `<notas>`, `<imagenes>` y `<referencias>` cuantifica los usos documentados, la presencia de especies espontáneas/ruderales/de vegetación secundaria y la densidad documental del catálogo.",
        "",
    ])
    if g8:
        lineas.append(img_md(g8, "Usos y rasgos ecológicos en notas"))
        lineas.append("")

    lineas.extend([
        "| Métrica complementaria | Valor |",
        "| :--- | :---: |",
        f"| Especies espontáneas, ruderales o de vegetación secundaria | {ruderal_n} ({pct(ruderal_n)}) |",
        f"| Fichas con sinónimos taxonómicos (`<sinonimos>`) | {datos['con_sinonimos']} ({pct(datos['con_sinonimos'])}) |",
        f"| Especies con patrón fenológico de gimnospermas | {datos['fenologia_tipo'].get('Gimnospermas (polinización/dispersión)', 0)} |",
        f"| Angiospermas con floración reportada 'todo el año' | {datos['floracion_continua']} |",
        f"| Total de fotografías enlazadas (promedio por ficha) | {datos['total_imagenes']} ({datos['total_imagenes'] / max(total, 1):.1f}) |",
        f"| Total de referencias bibliográficas (promedio por ficha) | {datos['total_referencias']} ({datos['total_referencias'] / max(total, 1):.1f}) |",
    ])

    # ==========================================================================
    # SECCIÓN 9: ANÁLISIS DE LAS 35 VARIABLES DE <datos_adicionales>
    # ==========================================================================
    lineas.extend([
        "",
        "## 9. Análisis Estadístico de las 35 Variables de `<datos_adicionales>`",
        "",
        f"El bloque analítico `<datos_adicionales>` está presente en **{n_da} de {total} fichas** ({pct(n_da)}) y consolida 35 variables estandarizadas sobre clasificación superior, ecología, arquitectura caulinaria, morfología foliar detallada y biología reproductiva.",
        "",
        "### 9.1. Supergrupos, Rasgos Ecológicos, Defensivos y Arquitectura Caulinaria",
        "",
    ])
    if g9:
        lineas.extend([img_md(g9, "Supergrupos taxonómicos y rasgos binarios"), ""])
    if g10:
        lineas.extend([img_md(g10, "Arquitectura del tallo y suculencia"), ""])

    lineas.extend([
        "| Supergrupo taxonómico (`<supergrupo>`) | Especies | % de fichas con DA |",
        "| :--- | :---: | :---: |",
    ])
    for sg, cnt in datos['da_conteos']['supergrupo'].most_common():
        lineas.append(f"| {sg} | {cnt} | {pct(cnt, n_da)} |")

    lineas.extend([
        "",
        "| Rasgo ecológico, estructural o defensivo | `si` | `no` | `NA` / `DD` / otro |",
        "| :--- | :---: | :---: | :---: |",
    ])
    rasgos_bin_tabla = [
        ('ruderal', 'Comportamiento ruderal (`<ruderal>`)'),
        ('medicinal', 'Uso medicinal (`<medicinal>`)'),
        ('espinas', 'Presencia de espinas (`<espinas>`)'),
        ('espinas_pareadas', 'Espinas pareadas en tallo (`<espinas_pareadas>`)'),
        ('espinas_solitarias', 'Espinas o aguijones solitarios (`<espinas_solitarias>`)'),
        ('latex', 'Presencia de látex (`<latex>`)'),
        ('roseta_apical', 'Roseta apical (`<roseta_apical>`)'),
        ('raices_adventicias', 'Raíces adventicias (`<raices_adventicias>`)'),
        ('madera_tallo', 'Tallo lignificado (`<madera_tallo>`)'),
    ]
    for tag, etq_b in rasgos_bin_tabla:
        c = datos['da_conteos'][tag]
        si_n = c.get('si', 0)
        no_n = c.get('no', 0)
        otro_n = max(0, n_da - si_n - no_n)
        lineas.append(f"| {etq_b} | {si_n} ({pct(si_n, n_da)}) | {no_n} ({pct(no_n, n_da)}) | {otro_n} ({pct(otro_n, n_da)}) |")

    part_top = [
        (k, v) for k, v in datos['da_conteos']['particularidades_vegetativas'].most_common()
        if normalizar_ascii(k) not in ('na', 'dd', 'ninguna destacada', 'ninguna')
    ][:4]
    part_top_txt = ", ".join(f"{k}: {v} ({pct(v, n_da)})" for k, v in part_top) if part_top else "Ninguna"
    lineas.extend([
        "",
        "| Variable arquitectónica / descriptiva | Distribución observada |",
        "| :--- | :--- |",
        f"| Ramificación del tallo (`<ramificacion_tallo>`) | {resumen_cat('ramificacion_tallo', 6)} |",
        f"| Suculencia (`<suculencia>`) | {resumen_cat('suculencia', 8)} |",
        f"| Particularidades vegetativas (`<particularidades_vegetativas>`) | Sin particularidades (`NA` / `ninguna destacada`): {datos['da_particularidades_sin_dato']} ({pct(datos['da_particularidades_sin_dato'], n_da)}); Con particularidades diagnósticas: {datos['da_particularidades_con_dato']} ({pct(datos['da_particularidades_con_dato'], n_da)}) (principales: {part_top_txt}; *(total: {len(datos['da_conteos']['particularidades_vegetativas'])} variantes)*) |",
        "",
        "### 9.2. Morfología, Filotaxis y Dimensiones Foliares",
        "",
    ])
    if g11:
        lineas.extend([img_md(g11, "Morfología foliar básica, filotaxis y textura del envés"), ""])
    if g12:
        lineas.extend([img_md(g12, "Forma de hoja, forma de folíolo, base y ápice"), ""])
    if g13:
        lineas.extend([img_md(g13, "Dimensiones foliares, pecíolo y folíolos primarios"), ""])

    lineas.extend([
        "| Atributo foliar | Categorías principales (conteo y %) |",
        "| :--- | :--- |",
        f"| Tipo de hoja (`<tipo_hoja>`) | {resumen_cat('tipo_hoja', 4)} |",
        f"| Subtipo de hoja (`<subtipo_hoja>`) | {resumen_cat('subtipo_hoja', 6)} |",
        f"| Persistencia (`<persistencia_hoja>`) | {resumen_cat('persistencia_hoja', 5)} |",
        f"| Filotaxis (`<filotaxis>`) | {resumen_cat('filotaxis', 8)} |",
        f"| Presencia de pecíolo (`<peciolo>`) | {resumen_cat('peciolo', 4)} |",
        f"| Textura del envés (`<textura_enves>`) | {resumen_cat('textura_enves', 5)} |",
        f"| Forma de la hoja (`<forma_hoja>`) | {resumen_cat('forma_hoja', 6)} |",
        f"| Forma de folíolo (`<forma_foliolo>`) | {resumen_cat('forma_foliolo', 6)} |",
        f"| Base foliar (`<base_hoja>`) | {resumen_cat('base_hoja', 6)} |",
        f"| Ápice foliar (`<apice_hoja>`) | {resumen_cat('apice_hoja', 6)} |",
        f"| Margen foliar (`<margen_hoja>`) | {resumen_cat('margen_hoja', 6)} |",
        "",
        "| Variable cuantitativa foliar | Fichas aplicables (`n`) | Mediana (máx.) | Rango global observado |",
        "| :--- | :---: | :---: | :---: |",
    ])
    metricas_fol = [
        ('`<largo_hoja>` (cm)', datos['da_largo_hoja'], 'cm'),
        ('`<largo_foliolo>` (cm, hojas compuestas)', datos['da_largo_foliolo'], 'cm'),
        ('`<largo_peciolo>` (cm, hojas pecioladas)', datos['da_largo_peciolo'], 'cm'),
    ]
    for etq_m, lista_m, u_m in metricas_fol:
        if lista_m:
            med_m = np.median([x[1] for x in lista_m])
            gmin_m = min(x[0] for x in lista_m)
            gmax_m = max(x[1] for x in lista_m)
            lineas.append(f"| {etq_m} | {len(lista_m)} | {med_m:.1f} {u_m} | {gmin_m:g}–{gmax_m:g} {u_m} |")
        else:
            lineas.append(f"| {etq_m} | 0 | — | — |")

    if datos['da_foliolos_prim']:
        med_f = np.median([x[1] for x in datos['da_foliolos_prim']])
        gmin_f = min(x[0] for x in datos['da_foliolos_prim'])
        gmax_f = max(x[1] for x in datos['da_foliolos_prim'])
        lineas.append(
            f"| `<foliolos_prim_numero>` (unidades primarias; {datos['da_foliolos_pares_n']} en pares) | "
            f"{len(datos['da_foliolos_prim'])} | {med_f:g} | {gmin_f:g}–{gmax_f:g} |"
        )

    lineas.extend([
        "",
        "### 9.3. Biología Reproductiva, Margen, Inflorescencias, Frutos y Estróbilos",
        "",
    ])
    if g14:
        lineas.extend([img_md(g14, "Sistema sexual, sexualidad floral, simetría y perianto"), ""])
    if g15:
        lineas.extend([img_md(g15, "Margen foliar, inflorescencias y frutos"), ""])

    lineas.extend([
        "| Atributo reproductivo | Distribución observada (conteo y %) |",
        "| :--- | :--- |",
        f"| Sistema sexual (`<sistema_sexual>`) | {resumen_cat('sistema_sexual', 6)} |",
        f"| Sexualidad floral (`<sexualidad_floral>`) | {resumen_cat('sexualidad_floral', 6)} |",
        f"| Simetría floral (`<simetria_floral>`) | {resumen_cat('simetria_floral', 6)} |",
        f"| Perianto (`<perianto>`) | {resumen_cat('perianto', 4)} |",
        f"| Inflorescencia (`<inflorescencia>`) | {resumen_cat('inflorescencia', 6)} |",
        f"| Fruto (`<fruto>`) | {resumen_cat('fruto', 6)} |",
    ])

    if datos['da_estrobilos']:
        med_e = np.median([x[1] for x in datos['da_estrobilos']])
        gmin_e = min(x[0] for x in datos['da_estrobilos'])
        gmax_e = max(x[1] for x in datos['da_estrobilos'])
        lineas.extend([
            "",
            f"**Estróbilos femeninos en gimnospermas (`<largo_estrobilos_fem>`):** {len(datos['da_estrobilos'])} especies con dato; "
            f"mediana del largo máximo de **{med_e:.1f} cm** (rango global: **{gmin_e:g}–{gmax_e:g} cm**).",
            "",
            "| Rango de largo de estróbilo femenino | Especies | % de gimnospermas |",
            "| :--- | :---: | :---: |",
        ])
        for etq_e, _ in RANGOS_ESTROBILOS:
            cnt_e = datos['da_rangos_estrobilos'].get(etq_e, 0)
            lineas.append(f"| {etq_e} | {cnt_e} | {pct(cnt_e, len(datos['da_estrobilos']))} |")

    lineas.extend([
        "",
        "### 9.4. Cobertura y Completitud de las 35 Variables",
        "",
        "| # | Variable (`tag`) | Con dato aplicable | `NA` | `DD` | Sin etiqueta / vacío |",
        "| :---: | :--- | :---: | :---: | :---: | :---: |",
    ])
    for idx_t, tag in enumerate(TAGS_DATOS_ADICIONALES, start=1):
        cob = datos['da_cobertura'][tag]
        ap = cob.get('aplicable', 0)
        na_n = cob.get('NA', 0)
        dd_n = cob.get('DD', 0)
        fal_n = cob.get('faltante', 0)
        lineas.append(f"| {idx_t} | `<{tag}>` | {ap} ({pct(ap, n_da)}) | {na_n} | {dd_n} | {fal_n} |")

    # ==========================================================================
    # SECCIÓN 10: COMPARACIÓN ENTRE LA FICHA PRINCIPAL Y <datos_adicionales>
    # ==========================================================================
    lineas.extend([
        "",
        "## 10. Sección Especial: Comparación entre la Ficha Principal y `<datos_adicionales>`",
        "",
        "Esta sección contrasta los atributos inferidos directamente de los campos descriptivos de la ficha principal (`<etiquetas_superiores>`, `<datos_caracteristicas>` y `<notas>`) frente a los campos homólogos estandarizados en `<datos_adicionales>`, permitiendo detectar discrepancias de captura o información enriquecida desde literatura botánica externa.",
        "",
    ])
    if g16:
        lineas.extend([img_md(g16, "Comparación entre ficha principal y datos adicionales"), ""])

    lineas.extend([
        "| Dimensión comparada | Ficha principal | `<datos_adicionales>` | Concordancia | Diferencias / enriquecimiento |",
        "| :--- | :--- | :--- | :---: | :---: |",
    ])
    mapa_campos_comp = {
        'Tipo de hoja': ('`<tipo_hojas>` / `<hojas>`', '`<tipo_hoja>`'),
        'Grupo fenológico': ('`<polinizacion>` vs `<floracion>`', '`<supergrupo>` = Gimnospermas'),
        'Persistencia del follaje': ('`<hojas>`', '`<persistencia_hoja>`'),
        'Filotaxis': ('`<tipo_hojas>` / `<hojas>`', '`<filotaxis>`'),
        'Carácter ruderal': ('`<notas>`', '`<ruderal>`'),
        'Uso medicinal': ('`<notas>`', '`<medicinal>`'),
        'Presencia de espinas': ('`<notas>` / `<hojas>`', '`<espinas>`'),
        'Presencia de látex': ('`<notas>`', '`<latex>`'),
    }
    for eje, (src_p, src_da) in mapa_campos_comp.items():
        r_e = datos['comp_resumen'][eje]
        ev = r_e['evaluadas']
        co = r_e['concordantes']
        di = r_e['diferentes']
        lineas.append(f"| {eje} | {src_p} | {src_da} | {co}/{ev} ({pct(co, ev)}) | {di} |")

    lineas.extend([
        "",
        "### 10.1. Detalle Completo de Diferencias Detectadas",
        "",
    ])
    if datos['comp_diferencias']:
        lineas.extend([
            f"Se registraron **{len(datos['comp_diferencias'])} casos** con diferencias entre la ficha principal y `<datos_adicionales>`:",
            "",
            "| # | Dimensión comparada | Especie | Valor en ficha principal | Valor en `<datos_adicionales>` |",
            "| :---: | :--- | :--- | :--- | :--- |",
        ])
        for idx_d, d in enumerate(datos['comp_diferencias'], start=1):
            sp_fmt = f"*{d['especie']}*"
            vp_fmt = str(d['principal']).replace('|', '\\|')
            vda_fmt = str(d['datos_adicionales']).replace('|', '\\|')
            lineas.append(f"| {idx_d} | {d['dimension']} | {sp_fmt} | {vp_fmt} | {vda_fmt} |")
    else:
        lineas.append("No se detectaron diferencias entre la ficha principal y `<datos_adicionales>`.")

    with open(archivo_md_salida, 'w', encoding='utf-8') as f:
        f.write("\n".join(lineas) + "\n")

    print(f"Reporte estadístico generado en: {archivo_md_salida}")
    print(f"Gráficos guardados en: {carpeta_imgs}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description="Genera un reporte Markdown con gráficos estadísticos a partir de Fichas_XML."
    )
    parser.add_argument(
        "xml_entrada",
        nargs="?",
        default="fichas_arboles.xml",
        help="Ruta al archivo XML de entrada (por defecto: fichas_arboles.xml)"
    )
    parser.add_argument(
        "-o", "--out",
        default="reporte_estadistico_fichas.md",
        help="Ruta del archivo Markdown de salida (por defecto: reporte_estadistico_fichas.md)"
    )
    parser.add_argument(
        "--img-dir",
        default="graficos_reporte",
        help="Subcarpeta relativa donde guardar los gráficos PNG (por defecto: graficos_reporte)"
    )
    args = parser.parse_args()

    datos_analizados = analizar_xml(args.xml_entrada)
    generar_reporte_md(datos_analizados, args.xml_entrada, args.out, args.img_dir)
