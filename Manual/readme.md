# Manual para identificación de las especies de árboles en los CUs metropolitanos de la Universidad de Guadalajara, Jalisco, México

**Viacheslav Shalisko et al.**  
Departamento de Producción Forestal, CUCBA  
Departamento de Botánica y Zoología, CUCBA  
Departametno de Ciencias Ambientales, CUCBA  
Universidad de Guadalajara  
2016–2026

Repositorio: [`vshalisko/Arbolado/Manual`](https://github.com/vshalisko/Arbolado/tree/master/Manual)

---

## Contenido del repositorio

| Archivo | Descripción |
| :--- | :--- |
| `XML_a_fichas_HTML_ver2.py` | Script en Python que genera fichas HTML individuales por especie a partir del archivo XML maestro utilizando la hoja de estilos `ficha.css`. |
| `ficha.css` | Hoja de estilos CSS destinada a la visualización e impresión individual de cada ficha botánica en formato HTML. |
| `ficha_carta.css` | Hoja de estilos CSS diseñada para imprimir todas las fichas en hojas tamaño carta separadas dentro de un único documento HTML. |
| `fichas_a_XML_ver2.py` | Script en Python que extrae y consolida la información de fichas HTML individuales hacia un archivo XML estructurado. |
| `fichas_arboles.xml` | Archivo maestro en formato XML que concentra las fichas técnicas estandarizadas de las especies arbóreas del catálogo. |
| `fichas_arboles.xsd` | Esquema XML Schema (XSD) que define la estructura, los diccionarios controlados y las restricciones de formato para validar `fichas_arboles.xml`. |
| `generador_html_unificado.py` | Script en Python que compila todas las fichas del XML en un solo documento HTML enlazado a `ficha_carta.css` para su impresión. |
| `generador_lista_especies_md.py` | Script en Python que genera listados en formato Markdown con los nombres científicos y comunes principales de las especies. |
| `generador_reporte_estadistico.py` | Script en Python que elabora un reporte estadístico en Markdown acompañado de gráficos PNG sobre la composición del catálogo. |
| `generador_reporte_proteccion.py` | Script en Python que identifica y reporta en Markdown las especies con estatus de protección en UICN, NOM-059-SEMARNAT-2010 y CITES. |
| `validador_fichas_xml.py` | Script en Python que audita la sintaxis, conformidad XSD, diccionarios controlados y consistencia de `fichas_arboles.xml` generando un reporte Markdown. |
| `descripcion_estructura_fichas_xml.md` | Descripción Técnica de la Estructura y Contenido de las Fichas XML. |

---
