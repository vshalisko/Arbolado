# Descripción Técnica de la Estructura y Contenido de las Fichas XML (Versión Actualizada)

Las fichas del catálogo de arbolado metropolitano de la Universidad de Guadalajara se almacenan en formato XML (`fichas_arboles.xml` y `ficha_arboles_ver2.xml`) bajo una estructura formal definida por el esquema `esquema_xml` (`fichas_arboles.xsd`) y auditada por `script_validador.py`. Cada registro de especie combina dos capas complementarias: una ficha descriptiva orientada a la publicación y lectura humana (taxonomía, rasgos morfológicos, fenología, notas, galería fotográfica y bibliografía) y un bloque analítico estandarizado (`<datos_adicionales>`) ampliado a **35 variables** para consultas cuantitativas, validación de coherencia biológica, generación de reportes estadísticos y construcción de claves dicotómicas. El presente documento detalla cada etiqueta (`tag`), la característica botánica o técnica que representa, el tipo de valores admitidos y las reglas o comentarios operativos relevantes para un especialista externo.

## 1. Arquitectura General del Documento XML

El documento XML se organiza de forma jerárquica bajo un único elemento raíz que agrupa el conjunto completo de especies (142 fichas en `Ficha_XML_1` y `Ficha_XML_2`). El esquema XSD exige que los bloques principales dentro de cada especie aparezcan en una secuencia fija, distinguiendo entre elementos obligatorios para la compilación HTML y bloques o campos opcionales.

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<fichas_arboles>` | Elemento raíz del catálogo completo de especies. | Contenedor de elementos `<ficha>` (`maxOccurs="unbounded"`). | Requiere el atributo `total_fichas` (`xs:positiveInteger`), cuyo valor debe coincidir con el número real de nodos `<ficha>`. |
| `<ficha>` | Registro individual completo de una especie arbórea o arborescente. | Secuencia ordenada de 7 bloques obligatorios y 1 bloque opcional (`<datos_adicionales>`). | Requiere el atributo `archivo` (`NombreArchivoHTMLType`: `[A-Za-z0-9_-]+\.html`, sin espacios). |
| `<metadata_archivo>` | Metadatos técnicos para la generación del archivo HTML individual. | Contenedor secuencial (`MetadataArchivoType`). | Obligatorio en cada `<ficha>`. |
| `<etiquetas_superiores>` | Indicadores visuales rápidos que encabezan la ficha impresa o web. | Contenedor secuencial (`EtiquetasSuperioresType`). | Obligatorio en cada `<ficha>`. |
| `<taxonomia>` | Identificación nominal y nomenclatural de la especie. | Contenedor secuencial (`TaxonomiaType`). | Obligatorio en cada `<ficha>`. |
| `<datos_caracteristicas>` | Ficha técnica descriptiva (familia, origen, conservación, porte, morfología y fenología). | Contenedor secuencial (`DatosCaracteristicasType`). | Obligatorio; todos sus hijos directos portan el atributo `etiqueta_original`. |
| `<notas>` | Información complementaria ecológica, etnobotánica, de manejo o normativa. | Texto mixto (`MixedTextType`). | Obligatorio en el esquema XSD; admite formato en línea (`<i>`, `<b>`, etc.). |
| `<imagenes>` | Galería fotográfica asociada a la ficha de la especie. | Contenedor de 1 o más nodos `<imagen>` (`ImagenesType`). | Obligatorio; típicamente agrupa 4 fotografías diagnósticas. |
| `<referencias>` | Fuentes bibliográficas que respaldan la información de la ficha. | Contenedor de 1 o más nodos `<referencia>` (`ReferenciasType`). | Obligatorio en cada `<ficha>`. |
| `<datos_adicionales>` | Matriz estandarizada de **35 variables** categóricas, binarias, descriptivas y métricas. | Contenedor secuencial (`DatosAdicionalesType`, `minOccurs="0"`). | Opcional en el XSD; sus elementos internos son opcionales en el esquema (`minOccurs="0"`) para compatibilidad gradual, y su contenido se audita en `script_validador.py` mediante advertencias no bloqueantes. |

## 2. Metadatos, Etiquetas Superiores y Taxonomía

Los primeros tres bloques de cada `<ficha>` vinculan el registro XML con su archivo HTML de salida, asignan las insignias de frecuencia y arquitectura foliar que aparecen en la parte superior de la ficha y establecen la nomenclatura científica y común de la especie.

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<nombre_archivo>` | Nombre del archivo HTML correspondiente a la ficha. | `NombreArchivoHTMLType` (`[A-Za-z0-9_-]+\.html`). | Debe coincidir exactamente con el atributo `archivo` de `<ficha>`. |
| `<titulo_documento>` | Título de la página o ficha individual. | Cadena no vacía (`NonEmptyString`). | Límite recomendado: 45 caracteres. En híbridos debe conservar el símbolo `×` si aparece en `<nombre_cientifico>` (p. ej., `Citrus × limon` en `Ficha_XML_1`, aunque cuando se omite `×` en el título el validador emite advertencia). |
| `<frecuencia_abundancia>` | Categoría de abundancia observada en los Centros Universitarios metropolitanos. | Lista cerrada (`FrecuenciaAbundanciaType`): `"Especie muy frecuente"`, `"Especie frecuente"`, `"Especie escasa"`, `"Especie muy escasa"`. | Campo controlado de forma estricta; valores fuera de esta lista generan un error bloqueante. |
| `<tipo_hojas>` | Descriptor sintético de tipo de hoja y filotaxis para la etiqueta superior derecha. | Cadena no vacía (`NonEmptyString`). | Límite recomendado: 55 caracteres (p. ej., `"Hojas simples alternas"`, `"Hojas compuestas bipinnadas alternas"`, `"Hojas aciculares"`). |
| `<nombre_comun>` | Nombre vernáculo principal utilizado en la ficha. | Cadena no vacía (`NonEmptyString`). | Límite recomendado: 45 caracteres. |
| `<nombre_cientifico>` | Binomio científico (género y epíteto específico, con `×` en híbridos). | Cadena no vacía (`NonEmptyString`). | Límite recomendado: 45 caracteres. Se usa para verificar la coherencia del nombre de archivo (`Genero_especie.html`). |
| `<autor_taxonomico>` | Autor o autores del taxón según nomenclatura botánica. | Cadena no vacía (`NonEmptyString`). | Límite recomendado: 55 caracteres (p. ej., `(L.) Osbeck`, `B.L.Rob. & Greenm.`). |
| `<nombre_completo>` | Nombre científico completo seguido del autor taxonómico. | Cadena no vacía (`NonEmptyString`). | Límite recomendado: 90 caracteres. |

## 3. Datos Descriptivos y Características Botánicas (`<datos_caracteristicas>`)

El bloque `<datos_caracteristicas>` concentra los atributos botánicos, geográficos y normativos de la ficha descriptiva. Cada elemento hijo incluye obligatoriamente el atributo `etiqueta_original`, que conserva el rótulo legible utilizado al renderizar la ficha en HTML (por ejemplo, `etiqueta_original="Lista Roja UICN"`).

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<familia>` | Familia botánica (y opcionalmente subfamilia). | `DatoCaracteristicaStringType` (cadena no vacía con `@etiqueta_original`). | Límite recomendado: 45 caracteres. Puede incluir subfamilia entre paréntesis, p. ej., `Fabaceae (subfam. Caesalpinioideae)`. |
| `<sinonimos>` | Sinónimos taxonómicos relevantes del taxón. | `DatoCaracteristicaMixedType` (opcional, `minOccurs="0"`). | Límite recomendado: 140 caracteres. Admite etiquetas `<i>` y `<b>`; debe evitar saltos de línea o sangrías iniciales. |
| `<nombres_comunes>` | Otros nombres comunes en español, inglés u otras lenguas. | `DatoCaracteristicaMixedType` (`xs:choice` con `<otros_nombres_comunes>`). | Límite recomendado: 120 caracteres. El XSD acepta ambas etiquetas, pero `script_validador.py` señala `<otros_nombres_comunes>` como tag divergente que debe normalizarse a `<nombres_comunes>` (y recomienda `etiqueta_original="Otros nombres comunes"` si aún aparece la variante). |
| `<origen>` | Distribución geográfica nativa u origen biogeográfico. | `DatoCaracteristicaStringType`. | Límite recomendado: 100 caracteres. La variante histórica `<procedencia_geografica>` se reporta como tag divergente a normalizar. |
| `<lista_roja_uicn>` | Categoría de riesgo global en la Lista Roja de la UICN. | Lista cerrada (`ListaRojaUICNType`): `"LC (preocupación menor)"`, `"NT (casi amenazada)"`, `"VU (vulnerable)"`, `"EN (en peligro)"`, `"CR (en peligro crítico)"`, `"EW (extinta en estado silvestre)"`, `"EX (extinta)"`, `"DD (datos insuficientes)"`, `"NE (no evaluado)"`. | Atributo `@etiqueta_original` fijo `"Lista Roja UICN"`. La variante `<estatus_en_la_lista_roja_uicn>` es marcada como tag divergente. |
| `<nom_059_semarnat_2010>` | Categoría de riesgo en la norma oficial mexicana NOM-059-SEMARNAT-2010. | Lista cerrada opcional (`Nom059Type`, `minOccurs="0"`): `"P (en peligro de extinción endémica)"`, `"P (en peligro de extinción no endémica)"`, `"A (amenazada endémica)"`, `"A (amenazada no endémica)"`, `"Pr (sujeta a protección especial endémica)"`, `"Pr (sujeta a protección especial no endémica)"`, `"E (probablemente extinta en el medio silvestre endémica)"`. | Atributo `@etiqueta_original` fijo `"NOM-059-SEMARNAT-2010"`. Se incluye únicamente cuando la especie figura en la norma. |
| `<presencia_en_cus_metropolitanos>` | Presencia registrada en los 8 Centros Universitarios metropolitanos de la UdeG. | Patrón controlado (`PresenciaCUsType`): `"todos"`, `"todos excepto <CU>"`, o lista separada por comas de `CUAAD`, `CUCBA`, `CUCEA`, `CUCEI`, `CUCS`, `CUCSH`, `CUGuadalajara`, `CUTonala`. | Atributo `@etiqueta_original` fijo `"Presencia en CUs metropolitanos"`. No admite mayúsculas en `"todos"` ni erratas como `"GUTonala"`. |
| `<altura>` | Rango de altura habitual del individuo en metros y notas breves de porte. | `DatoCaracteristicaStringType`. | Límite recomendado: 65 caracteres (p. ej., `10–25 m en cultivo, hasta 35 m en condiciones naturales`). |
| `<hojas>` | Descripción morfológica narrativa del follaje (tipo, forma, margen, disposición, persistencia). | `DatoCaracteristicaStringType`. | Límite recomendado: 200 caracteres. |
| `<estructuras_reproductivas>` | Descripción narrativa de inflorescencias, flores, conos y frutos o semillas. | `DatoCaracteristicaStringType`. | Límite recomendado: 210 caracteres. |
| `<floracion>` | Época o estacionalidad de floración (exclusivo de angiospermas). | `DatoCaracteristicaStringType`. | Límite recomendado: 50 caracteres. Forma un par obligatorio con `<fructificacion>` mediante `<xs:choice>`; no debe mezclarse con etiquetas de gimnospermas. |
| `<fructificacion>` | Época de fructificación (exclusivo de angiospermas). | `DatoCaracteristicaStringType`. | Límite recomendado: 70 caracteres. Pareja obligatoria de `<floracion>`. |
| `<polinizacion>` | Época de polinización (exclusivo de gimnospermas). | `DatoCaracteristicaStringType`. | Límite recomendado: 50 caracteres. Forma un par obligatorio con `<dispersion_de_semillas>`; incompatible con `<floracion>`/`<fructificacion>`. |
| `<dispersion_de_semillas>` | Época de dispersión de semillas y maduración de conos (exclusivo de gimnospermas). | `DatoCaracteristicaStringType`. | Límite recomendado: 70 caracteres. Pareja obligatoria de `<polinizacion>`. |

## 4. Notas, Galería Fotográfica y Referencias Bibliográficas

Estos tres bloques cierran la ficha descriptiva principal. Los elementos de contenido mixto (`MixedTextType`) permiten anidar etiquetas semánticas XML (`<i>`, `<b>`, `<em>`, `<strong>`, `<sub>`, `<sup>`) directamente en el árbol XML para resaltar nombres científicos o términos técnicos, evitando texto HTML escapado.

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<notas>` | Observaciones ecológicas, usos (ornamental, medicinal, alimenticio, maderable), toxicidad, exudados, espinas o estatus CITES. | `MixedTextType` (texto mixto). | Límite recomendado: 300 caracteres. |
| `<imagenes>` | Contenedor de las fotografías de la especie. | Secuencia de 1 o más elementos `<imagen>`. | Obligatorio; agrupa los registros gráficos de la ficha. |
| `<imagen>` | Unidad individual de fotografía y su descripción asociada. | Contenedor secuencial de `<ruta>`, `<alt>` (opcional) y `<pie_de_foto>`. | Se repite al menos una vez dentro de `<imagenes>`. |
| `<ruta>` | Ruta relativa al archivo fotográfico en disco. | `RutaImagenType` (`[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.jpg`). | El nombre de la subcarpeta debe coincidir con el atributo `archivo` sin `.html` y el descriptor tras `_` debe iniciar en mayúscula (p. ej., `Persea_americana/PA_Hoja.jpg`). |
| `<alt>` | Texto alternativo descriptivo de la imagen para accesibilidad web. | `NonEmptyString` (`minOccurs="0"`). | Opcional; si se omite, el generador HTML utiliza solo el pie de foto. |
| `<pie_de_foto>` | Leyenda descriptiva impresa bajo cada fotografía. | `MixedTextType` (texto mixto). | Límite recomendado: 85 caracteres. |
| `<referencias>` | Contenedor de las citas bibliográficas de la ficha. | Secuencia de 1 o más elementos `<referencia>`. | Obligatorio en cada `<ficha>`. |
| `<referencia>` | Cita bibliográfica completa en formato académico. | `MixedTextType` (texto mixto). | Límite recomendado: 240 caracteres. No debe contener saltos de línea internos ni etiquetas HTML literales sin parsear. |

## 5. Bloque Analítico Estandarizado (`<datos_adicionales>`)

El bloque `<datos_adicionales>` se ubica al final de cada `<ficha>` (con `minOccurs="0"` en `fichas_arboles.xsd`) y agrupa actualmente **35 variables** en secuencia fija, integrando los 21 campos originales, las 5 variables arquitectónicas y vegetativas incorporadas en `datos_adicionales_especies_v6.csv` y los 9 descriptores morfológicos detallados añadidos desde `datos_morfologicos_nuevos_especies.csv` en `ficha_arboles_ver2.xml`. A diferencia del bloque principal, cualquier inconsistencia contra los diccionarios o formatos de rango en `<datos_adicionales>` se reporta en `script_validador.py` como **advertencia no bloqueante**.

En todo este bloque rige la distinción estricta entre dos códigos especiales: **`NA`** (no aplicable por razones biológicas o morfológicas, como las variables florales en gimnospermas, los folíolos en hojas simples o los tipos de espinas en plantas inermes) y **`DD`** (datos insuficientes, cuando el rasgo aplica al taxón pero aún no se ha documentado). Asimismo, los rangos numéricos en centímetros se escriben entre corchetes (`[min-max]`) excluyendo valores atípicos y evitando expresiones como `"hasta"`.

### 5.1. Clasificación Taxonómica Superior, Rasgos Ecológicos y Defensivos

Este subconjunto ubica a la especie dentro de los grandes clados vegetales y registra mediante variables binarias sus atributos ecológicos, utilitarios y defensivos, diferenciando ahora la presencia general de espinas de su disposición pareada o solitaria sobre el tallo.

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<supergrupo>` | Gran grupo taxonómico o clado al que pertenece la familia de la especie. | Lista controlada (`DA_SUPERGRUPO`): `"Angiospermas basales"`, `"Eudicotiledóneas basales"`, `"Eudicotiledóneas rósidas"`, `"Eudicotiledóneas superastéridas (Caryophyllales y afines)"`, `"Eudicotiledóneas astéridas"`, `"Monocotiledóneas"`, `"Gimnospermas"`, `"Helechos"`, `"DD"`. | Determina la aplicabilidad de las variables reproductivas y de estróbilos. |
| `<ruderal>` | Capacidad de crecimiento espontáneo en sitios perturbados, ambientes ruderales o vegetación secundaria. | Binario (`DA_BINARIO`): `"si"`, `"no"`, `"DD"`. | Se deriva de las notas ecológicas y la literatura del catálogo. |
| `<medicinal>` | Presencia de uso medicinal documentado. | Binario (`DA_BINARIO`): `"si"`, `"no"`, `"DD"`. | Refleja el registro explícito de uso medicinal en la ficha o fuentes consultadas. |
| `<espinas>` | Presencia de espinas o aguijones en tallos, ramas, hojas o pecíolos. | Binario (`DA_BINARIO`): `"si"`, `"no"`, `"DD"`. | No considera ornamentaciones espinosas exclusivas del fruto (p. ej., en *Annona muricata* o *Ricinus communis* toma el valor `"no"`). |
| `<espinas_pareadas>` | Presencia de espinas dispuestas en pares sobre el tallo (p. ej., estípulas espinescentes pareadas). | Binario con `NA` (`DA_BINARIO_NA`): `"si"`, `"no"`, `"NA"`, `"DD"`. | Cuando `<espinas>` es `"no"`, debe tomar obligatoriamente el valor `"NA"` (o `"DD"`). |
| `<espinas_solitarias>` | Presencia de espinas o aguijones solitarios sobre el tallo. | Binario con `NA` (`DA_BINARIO_NA`): `"si"`, `"no"`, `"NA"`, `"DD"`. | Cuando `<espinas>` es `"no"`, debe tomar obligatoriamente el valor `"NA"` (o `"DD"`). Si la especie tiene espinas foliares o en areolas/tríos y no en el tallo de forma solitaria ni pareada, ambas etiquetas toman `"no"`. |
| `<latex>` | Presencia de látex en los tejidos de la planta. | Binario (`DA_BINARIO`): `"si"`, `"no"`, `"DD"`. | Excluye gomas o resinas de coníferas y leguminosas (p. ej., en *Pinus* o *Albizia* toma `"no"`). |

### 5.2. Arquitectura Caulinaria, Filotaxis, Suculencia y Particularidades Vegetativas

Estas siete etiquetas describen la estructura general del tallo, la disposición de las hojas sobre el eje, el almacenamiento de agua en tejidos suculentos y otros rasgos vegetativos de valor diagnóstico.

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<ramificacion_tallo>` | Patrón de ramificación del tallo o porte arquitectónico. | Lista controlada: `"no se ramifica (monocaule)"`, `"ramifica desde la base (multicaule / basal)"`, `"ramifica en parte media o superior"`, `"DD"`. | Permite distinguir palmas o especies monocaules de arbustos/árboles multicaules o de copa ramificada. |
| `<filotaxis>` | Disposición de las hojas sobre el tallo o ramas. | Lista controlada: `"alternas"`, `"opuestas"`, `"opuestas decusadas"`, `"opuestas dísticas"`, `"verticiladas"`, `"en fascículos"`, `"en rosetas"`, `"NA"`, `"DD"`. | Toma `"NA"` en especies áfilas o con hojas reducidas a espinas sin disposición foliar aparente (*Cereus repandus*, *Opuntia ficus-indica*). |
| `<roseta_apical>` | Presencia de una roseta de hojas concentrada en la parte superior del tallo. | Binario (`DA_BINARIO`): `"si"`, `"no"`, `"DD"`. | Aplica típicamente a palmas, cícadas, *Yucca*, *Beaucarnea*, *Dracaena*, *Pandanus*, *Carica papaya* y *Pachypodium lamerei*. |
| `<suculencia>` | Presencia confirmada de suculencia y órgano donde se manifiesta. | Lista controlada: `"no"`, `"si"`, `"hojas suculentas"`, `"tallo suculento"`, `"tallo suculento (caudex basal)"`, `"tallo suculento (cladodios)"`, `"tallo suculento (paquicaule)"`, `"NA"`, `"DD"`. | Registra únicamente suculencia segura documentada en la literatura botánica. |
| `<raices_adventicias>` | Presencia de raíces adventicias visibles (aéreas, fúlcreas, rupícolas o caulinares). | Binario (`DA_BINARIO`): `"si"`, `"no"`, `"DD"`. | Distingue especies con raíces aéreas o zancos (p. ej., *Ficus*, *Pandanus utilis*, palmas, *Bambusa vulgaris*) de aquellas sin este rasgo. |
| `<madera_tallo>` | Presencia de madera verdadera (xilema secundario lignificado) en el tallo. | Binario (`DA_BINARIO`): `"si"`, `"no"`, `"DD"`. | Toma `"no"` en monocotiledóneas arborescentes (palmas, *Musa*, *Bambusa*, *Dracaena*, *Yucca*, *Beaucarnea*, *Pandanus*) y en *Carica papaya*. |
| `<particularidades_vegetativas>` | Rasgos vegetativos de interés diagnóstico no cubiertos por otras etiquetas. | Texto descriptivo no vacío, `"ninguna destacada"`, `"NA"` o `"DD"`. | Registra caracteres como yemas apicales cónicas con estípulas envolventes, braquiblastos, capitel (*crownshaft*), glándulas oleíferas, corteza exfoliante o cladodios. Cuando no hay rasgos destacados, admite tanto `"ninguna destacada"` como `"NA"`. |

### 5.3. Atributos Morfológicos y Métricos Foliares

Las catorce etiquetas foliares describen la arquitectura, persistencia, forma general de la hoja, forma del folíolo, textura abaxial, base, ápice, presencia y longitud de pecíolo, margen y dimensiones. Como actualización principal respecto a la versión inicial del catálogo, `<forma_hoja>` describe ahora la silueta de la hoja completa (usando categorías globales en hojas compuestas), mientras que la forma individual del folíolo se separa en `<forma_foliolo>`.

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<tipo_hoja>` | Organización básica de la lámina foliar. | Lista controlada (`DA_TIPO_HOJA`): `"simple"`, `"compuesta"`, `"NA"`, `"DD"`. | Cuando toma el valor `"simple"`, `<forma_foliolo>`, `<foliolos_prim_numero>` y `<largo_foliolo>` deben ser `"NA"` (o `"DD"`). |
| `<subtipo_hoja>` | Subdivisión arquitectónica de la hoja compuesta o forma especializada en hojas simples. | Lista controlada (`DA_SUBTIPO_HOJA`): `"bipinnada"`, `"imparipinnada"`, `"paripinnada"`, `"palmaticompuesta"`, `"pinnada"`, `"trifoliolada"`, `"tripinnada"`, `"bipinnada a tripinnada"`, `"bigeminada"`, `"pinnada o pinnatífida"`, `"acicular"`, `"escuamiforme"`, `"lineal"`, `"lobulada"`, `"palmadopartida"`, `"palmatilobulada"`, `"bilobada"`, `"reducida a espinas"`, `"NA"`, `"DD"`. | Las hojas simples con lámina ordinaria sin especialización morfológica particular llevan `"NA"`. En `datos_adicionales_especies_v6.csv` (*Casuarina equisetifolia*) aparece la variante `"escamiforme"`. |
| `<persistencia_hoja>` | Comportamiento estacional del follaje. | Lista controlada (`DA_PERSISTENCIA_HOJA`): `"perenne"`, `"caduca"`, `"parcialmente caduca"`, `"NA"`, `"DD"`. | En especies áfilas o con hojas reducidas a espinas sin follaje funcional (p. ej., *Cereus repandus*) lleva `"NA"`. |
| `<forma_hoja>` | Forma geométrica de la lámina (en hojas simples) o contorno global de la hoja compuesta. | Universo controlado (en simples, 48 variantes geométricas como `"elíptica"`, `"ovada"`, `"lanceolada"`, `"linear"`, `"palmatilobulada"`, `"pandurada (lira)"`; en compuestas, `"alargada"`, `"redondeada"` o `"triangular"`), más `"NA"` y `"DD"`. | En `ficha_arboles_ver2.xml`, las hojas compuestas ya no repiten aquí la forma del folíolo, sino su contorno general (`"alargada"`, `"redondeada"` o `"triangular"`). |
| `<forma_foliolo>` | Forma geométrica del folíolo individual en hojas compuestas. | Universo controlado (29 variantes geométricas como `"linear-oblonga"`, `"elíptica a ovada"`, `"lanceolada a oblonga"`, `"triangular (cola de pez)"`), más `"NA"` y `"DD"`. | En todas las especies con `<tipo_hoja>simple</tipo_hoja>` debe tomar el valor `"NA"` (o `"DD"`). |
| `<textura_enves>` | Textura o indumento de la superficie abaxial (envés) de la hoja o del folíolo. | Lista controlada: `"glabra"`, `"pubescente"`, `"tomentosa"`, `"NA"`, `"DD"`. | Toma `"NA"` en especies áfilas o con hojas reducidas a espinas sin lámina evaluable. |
| `<base_hoja>` | Forma de la base de la lámina (en hojas simples) o del folíolo (en compuestas). | Universo controlado (22 variantes como `"cuneada"`, `"cordada"`, `"peltada"`, `"decurrente"`, `"envainadora"`, `"oblicua"`, `"redondeada a cuneada"`), más `"NA"` y `"DD"`. | Estandarizado con un conjunto mínimo de términos botánicos; lleva `"NA"` en hojas aciculares, escuamiformes o reducidas a espinas sin base diferenciada. |
| `<apice_hoja>` | Forma del ápice de la lámina (en hojas simples) o del folíolo (en compuestas). | Universo controlado (17 variantes como `"acuminada"`, `"aguda"`, `"obtusa"`, `"redondeada"`, `"mucronada"`, `"truncada"`, `"obtusa a emarginada"`), más `"NA"` y `"DD"`. | Toma `"NA"` en hojas reducidas a espinas. |
| `<peciolo>` | Presencia o ausencia de pecíolo. | Binario con `NA` (`DA_BINARIO_NA`): `"si"`, `"no"`, `"NA"`, `"DD"`. | Lleva `"NA"` en hojas escuamiformes, aciculares o reducidas a espinas. |
| `<largo_peciolo>` | Longitud del pecíolo en centímetros. | Expresión regular (`REGEX_RANGO_CORCHETES`): `[min-max]` (p. ej., `[0.5-1.5]`), número, `"NA"` o `"DD"`. | Cuando `<peciolo>` es `"no"` o `"NA"`, debe tomar obligatoriamente `"NA"` (o `"DD"`). |
| `<margen_hoja>` | Forma del borde de la hoja simple o de los folíolos en hojas compuestas. | Universo controlado (`DA_MARGEN_HOJA`, 25 variantes): p. ej., `"entero"`, `"entero (filamentoso)"`, `"aserrado"`, `"crenado"`, `"dentado"`, `"lobulado"`, `"serrulado"`, `"entero y revoluto"`, `"escabroso"`, `"espinoso en la base"`, más `"NA"` y `"DD"`. | Lleva `"NA"` en hojas escuamiformes, aciculares o reducidas a espinas. |
| `<foliolos_prim_numero>` | Número o rango de folíolos de primer orden (pinnas en bipinnadas/tripinnadas, o folíolos en pinnadas/palmaticompuestas). | Expresión regular (`REGEX_FOLIOLOS_PRIM`): entero (p. ej., `3`, `5`), `[min-max]`, `[min-max] pares`, `[1] par`, `"NA"` o `"DD"`. | No debe confundirse con folíolos de segundo o tercer orden. En hojas simples es obligatorio `"NA"` (o `"DD"`). |
| `<largo_hoja>` | Longitud principal de la hoja completa en centímetros. | Expresión regular (`REGEX_RANGO_CORCHETES`): `[min-max]` (p. ej., `[10-18]`), número decimal/entero, `"NA"` o `"DD"`. | Excluye valores atípicos entre paréntesis de la literatura y evita `"hasta"`. En *Cereus repandus* (hojas reducidas a espinas) es `"NA"`. |
| `<largo_foliolo>` | Longitud principal del folíolo en centímetros (solo en hojas compuestas). | Expresión regular (`REGEX_RANGO_CORCHETES`): `[min-max]`, número, `"NA"` o `"DD"`. | En hojas simples debe ser `"NA"` (o `"DD"`). |

### 5.4. Biología Reproductiva, Frutos y Estróbilos

Este grupo documenta el sistema sexual de la planta, la arquitectura de la inflorescencia, la morfología floral, el tipo de fruto y, de forma exclusiva para gimnospermas, la longitud del estróbilo femenino.

| Tag | Característica que representa | Tipo de valores | Comentario |
| :--- | :--- | :--- | :--- |
| `<sistema_sexual>` | Distribución de los sexos entre flores e individuos de la especie. | Lista controlada (`DA_SISTEMA_SEXUAL`): `"monoica"`, `"dioica"`, `"andromonoica"`, `"polígama"`, `"ginomonoica"`, `"NA"`, `"DD"`. | Describe la condición sexual a nivel de individuo/población. |
| `<inflorescencia>` | Tipo arquitectónico completo de la inflorescencia o disposición floral. | Universo controlado (`DA_INFLORESCENCIA`, 70 variantes): p. ej., `"panículas"`, `"racimos terminales"`, `"corimbos compuestos de capítulos"`, `"panícula de umbelas"`, `"sicono"`, `"verticilastros"`, `"flores solitarios"`, más `"NA"` y `"DD"`. | Representa arreglos compuestos de segundo orden cuando existen y usa `"flores solitarios"` para floración solitaria. En gimnospermas debe ser `"NA"`. |
| `<simetria_floral>` | Plano de simetría de la flor. | Lista controlada (`DA_SIMETRIA_FLORAL`): `"actinomorfa"`, `"zigomorfa"`, `"ligeramente zigomorfa"`, `"actinomorfa y zigomorfa"`, `"actinomorfa (disco) / zigomorfa (liguladas)"`, `"NA"`, `"DD"`. | En gimnospermas debe ser `"NA"`. |
| `<perianto>` | Grado de desarrollo de las piezas estériles de la flor (cáliz, corola o tépalos). | Lista controlada (`DA_PERIANTO`): `"desarrollado"`, `"reducido"`, `"NA"`, `"DD"`. | `"reducido"` aplica a flores apétalas, aclamídeas o con perianto vestigial (p. ej., *Euphorbia*, *Ficus*, *Quercus*, *Salix*). En gimnospermas es `"NA"`. |
| `<sexualidad_floral>` | Presencia de estambres y/o carpelos funcionales en las flores individuales. | Lista controlada (`DA_SEXUALIDAD_FLORAL`): `"perfectas"`, `"unisexuales"`, `"unisexuales y perfectas"`, `"unisexuales y perfectas (andromonoecia)"`, `"unisexuales y perfectas (ginomonoecia)"`, `"unisexuales y perfectas (poligamodioecia)"`, `"unisexuales y perfectas (poligamomonoecia)"`, `"NA"`, `"DD"`. | Admite tanto la forma abreviada `"unisexuales y perfectas"` como sus variantes especificadas. En gimnospermas es `"NA"`. |
| `<fruto>` | Tipo morfológico principal del fruto o infrutescencia. | Universo controlado (`DA_FRUTO`, 21 variantes): p. ej., `"cápsula"`, `"drupa"`, `"baya"`, `"vaina"`, `"sámara"`, `"sicono"`, `"bellota"`, `"aquenio"`, `"hesperidio"`, `"cariópside"`, `"pomo"`, `"esquizocarpo"`, más `"NA"` y `"DD"`. | En gimnospermas debe ser `"NA"`. |
| `<largo_estrobilos_fem>` | Longitud del cono o estróbilo femenino maduro en centímetros (exclusivo de gimnospermas). | Expresión regular (`REGEX_RANGO_CORCHETES`): `[min-max]` (p. ej., `[15-30]`), número, `"NA"` o `"DD"`. | En todas las angiospermas (plantas con flor) debe ser `"NA"`. En gimnospermas aplica siempre y no debe ser `"NA"`. |

## 6. Reglas Transversales de Validación y Coherencia

Para garantizar que las fichas puedan compilarse a HTML sin desbordamientos visuales y que los datos analíticos mantengan integridad biológica, `script_validador.py` aplica verificaciones transversales que separan estrictamente los errores bloqueantes de las advertencias informativas.

| Regla o criterio | Ámbito de aplicación | Severidad en `script_validador.py` | Comportamiento esperado |
| :--- | :--- | :--- | :--- |
| Validación estructural y tipos cerrados principales | Todo el XML frente a `fichas_arboles.xsd`, frecuencias, UICN, NOM-059 y CUs. | Error bloqueante | Impide aprobar la compilación HTML hasta corregirse. |
| Prohibición de HTML escapado y saltos internos | Nodos `<referencia>` y cualquier otro texto de la ficha. | Error bloqueante | El marcado como `<i>` debe existir como nodo XML real, nunca como texto literal escapado. |
| Coherencia de nombres de archivo e imágenes | Atributo `archivo`, `<nombre_archivo>`, `<nombre_cientifico>` y `<ruta>`. | Error bloqueante en metadatos; advertencia en rutas/nomenclatura | Los archivos siguen `Genero_especie.html` y las fotos `Genero_especie/Prefijo_Elemento.jpg`. |
| Límites recomendados de longitud de texto | 21 apartados de la ficha descriptiva (de 45 a 300 caracteres). | Error no bloqueante (advertencia) | Previene desbordamientos en el diseño HTML de tamaño carta. |
| Coherencia biológica de `NA` en morfología foliar y armada | Bloque `<datos_adicionales>` (`forma_foliolo`, `foliolos_prim_numero`, `largo_foliolo`, `largo_peciolo`, `espinas_pareadas`, `espinas_solitarias`). | Error no bloqueante (advertencia) | Hojas simples llevan `NA` en folíolos y `forma_foliolo`; hojas sésiles o sin pecíolo llevan `NA` en `largo_peciolo`; especies sin espinas llevan `NA` en `espinas_pareadas` y `espinas_solitarias`. |
| Coherencia biológica de `NA` en reproducción | Bloque `<datos_adicionales>` (gimnospermas vs. angiospermas) y formato `[min-max]`. | Error no bloqueante (advertencia) | Gimnospermas llevan `NA` en variables florales y fruto, y rango en estróbilos; angiospermas llevan `NA` en estróbilos. |
