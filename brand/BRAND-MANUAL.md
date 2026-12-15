# OSINT-D2 / UNSEEN

**Manual de marca y especificación de rediseño integral · v1.0 · 9 de diciembre de 2026**

Estado: dirección artística acordada; especificación de implementación propuesta. No es una auditoría legal de marca ni una certificación de accesibilidad del producto final.

## 01 / Estrategia y posicionamiento

**Discover the unseen.** / Descubre lo que no es evidente.

OSINT-D2 es una herramienta de investigación de fuentes abiertas para analizar evidencias, relacionar información y documentar conclusiones verificables. La marca debe parecer un instrumento de investigación, no un producto de vigilancia ni una interfaz de ficción. Personalidad: científica, independiente, sobria, inquisitiva, precisa. Promesa: ayudar a comprender información dispersa, sin prometer una verdad automática.

Unseen nace de la percepción Gestalt: tres círculos incompletos hacen perceptible un triángulo que no está dibujado. Los fragmentos son fuentes; los cortes representan información incompleta; la disposición es correlación; el vacío central es la interpretación. La metáfora no equivale a una prueba: una inferencia necesita corroboración. El color Arctic expresa claridad y observación sin recurrir al verde de terminal ni al vinotinto de la marca personal de Doble-2.

Nombre público: **OSINT-D2**. Binario, paquete, repositorio y comandos: `osint-d2` (conservar compatibilidad). Unseen es territorio creativo, no una nueva denominación ni una segunda marca. El eslogan se usa en landing, banners y lanzamiento, no en cada componente. Descriptor: Open-source intelligence toolkit. En español: Herramienta de inteligencia de fuentes abiertas.

## 02 / Símbolo y arquitectura de logotipos

![Símbolo maestro sobre fondo oscuro](assets/mark-dark-background.png)

Construcción maestra propuesta: retícula cuadrada de 200 × 200 unidades. Tres discos de radio 31; centros separados 110, colocados en los vértices de un triángulo equilátero. Cada disco pierde un sector de 60° orientado al centro. Sin contorno ni radios en los cortes. El triángulo interior es transparente, no un relleno del color del fondo. Esta geometría reproduce el ajuste elegido en el explorador; se centra ópticamente dentro del área disponible. La separación permite que el observador complete la figura. Conservar rotación y proporción en todos los soportes.

![Variantes de símbolo](assets/variants.png)

| Variante | Aplicación | Regla |
|---|---|---|
| Master / Ice Signal | Fondo Deep Ink o Slate | Isotipo principal, 31/110 |
| Ink | Fondo Frost o blanco | Monocromo oscuro, 31/110 |
| White / Frost | Fondo oscuro o fotografía controlada | Monocromo claro |
| Micro | Favicons y tamaños 16–24 px | Radio 36, separación 100; probar raster real |
| Lockup horizontal | Navegación, README, encabezados | Símbolo a izquierda, texto a derecha |
| Lockup vertical | Portadas, avatares y posters | Símbolo arriba, texto abajo |

Área de respeto: al menos 0,5 radios alrededor de la silueta visible; en comunicación institucional, un radio. No es el borde del SVG, es el contorno de la figura. Tamaños de partida: símbolo maestro ≥32 px CSS / 10 mm impresos; micro 16–24 px; horizontal ≥130 px (validar texto). Por debajo del mínimo usar texto OSINT-D2, no deformar el símbolo. Los PNG micro incluidos son muestras de rasterización, no pruebas de reconocimiento con usuarios.

Wordmark: Space Grotesk Semibold/Bold (600–700), mayúsculas, tracking -0,035 em como punto de partida. Ajustar ópticamente OS, NT, guion y D2. No imitar la letra ultrapanorámica de las láminas iniciales; la marca necesita precisión editorial. No cortar letras hasta demostrar que mejora la lectura. Los lockups incluidos usan contornos de una fuente local de sustitución y son provisionales: reemplazarlos por Space Grotesk revisada y exportar a paths antes del lanzamiento. No incluir archivos de fuentes en el kit; obtenerlos de fuentes oficiales con sus licencias.

Prohibido: relleno del vacío triangular, rotar, estirar, añadir brillos, biseles, sombras o gradientes al signo, ponerlo dentro de un escudo, añadir un cuarto fragmento, recolorear cada disco, usar el azul pálido sobre blanco sin contraste, o convertir la figura de Kanizsa en una afirmación de exclusividad legal. La forma clásica es conocida; hacer búsqueda de similitud visual y de marcas antes de registrar.

## 03 / Arctic: color como información

![Paleta Arctic](assets/palette.png)

| Token primitivo | HEX | Rol |
|---|---|---|
| Deep Ink | #101820 | Profundidad, base oscura |
| Slate | #253745 | Superficies y estructura |
| Ice Signal | #A7DDF5 | Acento distintivo, selección, foco en oscuro |
| Mist | #92A7B5 | Texto secundario oscuro |
| Frost | #EFF6FA | Texto claro y base de informes |
| Depth | #497FA5 | Gráficos secundarios, no texto normal sobre blanco |
| Ink Link | #245B7A | Enlaces, foco y acciones en tema claro |

Los colores funcionales no son la identidad. Verde = corroboración / éxito operativo según contexto; ámbar = pendiente o incertidumbre; rojo = contradicción, fallo o alerta; gris = no evaluado. Siempre acompañar de texto o forma. No usar verde para certificar identidades sin evidencia ni rojo para etiquetar a una persona como peligrosa.

Distribución de referencia en composiciones oscuras: 65% Deep Ink, 20% superficies, 10% blancos/grises, 5% Ice Signal. No convertir cada tarjeta, icono o título en azul. En modo claro usar papel Frost o blanco, Ink para contenido y enlaces Ink Link. Los botones primarios oscuros usan Ice Signal + Deep Ink; los claros, Ink Link + blanco. El tema claro no es una inversión automática del oscuro.

El archivo `tokens/brand.json` define primitivas, semánticas por tema y estados. `tokens/brand.css` traduce los mismos nombres. No dispersar HEX en componentes. Las aplicaciones de impresión y terminal usan adaptadores. Para textos normales objetivo 4,5:1, para grandes 3:1 y controles/indicadores relevantes 3:1; comprobar pares reales, hover, foco, disabled, gráficos y estados. No presentar Mist sobre Frost como texto normal. No emplear Depth como texto pequeño sin comprobar contraste.

## 04 / Tipografía, composición y gramática

Space Grotesk: identidad, encabezados, números destacados. Inter: contenido, UI, tablas. IBM Plex Mono: comandos, IDs, timestamps, código, logs. Mantener fuentes con fallback local (`system-ui`, `monospace`) y licencias; para PDF e i18n usar fuentes con glifos completos, p. ej. Noto Sans Arabic y Noto Sans para cirílico cuando sea necesario. No depender de una conexión a Google Fonts en una aplicación local. No traducir nombres de comandos.

Escala web propuesta: hero 56–72 px, H1 36–48, H2 26–32, H3 20–24, UI 14–16, metadatos 12–13. Interlineado 1,45–1,65 para lectura, 1,05–1,2 para display. Tablas con cifras tabulares. Espaciado base 4 px; 4/8/12/16/24/32/48/64/96. Radios: 4 controles compactos, 8 superficies, 12 paneles destacados; no redondear todo como cápsulas. Bordes 1 px, sombras discretas solo para capas flotantes. Retícula desktop 12 columnas y márgenes 24–48; tablet 8 columnas; móvil 4. No crear tarjetas por cada dato: usar alineación, divisiones y jerarquía.

Gramática Unseen: fragmentos ampliados fuera de encuadre para portadas; arcos y sectores para diagramas; puntos y líneas finas para relaciones; geometría de 60° para composición editorial; vacío para separar hipótesis de hallazgos. Los patrones decorativos deben quedar fuera de zonas de lectura, ser estáticos por defecto y no simular datos reales. Iconografía lineal, stroke 1,5–2 px, base 24 px. Formas distintas para estados, no depender solo del color. Evitar mapas ficticios, lluvia de código, radares, luces neón, máscaras, HUD y estética de «clasificado» no justificada.

Movimiento: 120–180 ms para feedback; 200–300 ms para paneles; una revelación 600–900 ms opcional en landing. Los tres fragmentos pueden acercarse hasta que se perciba el vacío central. No llenar el triángulo, no animar indefinidamente, no ocultar contenido hasta terminar una animación. `prefers-reduced-motion`, modo sin animación en terminal y contenido accesible al teclado.

## 05 / Contrato de evidencia y voz

Separar dos dimensiones: estado operativo (en cola, ejecutando, completado, error, cancelado) y estado epistemológico (observado, candidato, corroborado, contradictorio, inferido, no evaluado). Un escaneo exitoso no implica una coincidencia de identidad. Una fuente observada tampoco demuestra a quién pertenece. Mantener los estados reales existentes y mapearlos de forma explícita; no inventar verificación por diseño.

Mostrar fuente, fecha/hora y zona, criterio de coincidencia, limitaciones y enlaces autorizados cuando estén disponibles. No fabricar metadatos ausentes. Etiquetar confianza como estimación del modelo o puntuación heurística según procedencia; no convertirla en probabilidad calibrada. Una escala numérica se usa solo si el sistema realmente la produce; no generar porcentajes decorativos. Señalar resultados parciales y errores de fuentes sin confundirlos con ausencia de resultados. Los análisis sensibles conservan sus restricciones y advertencias; no ampliar recolección, exposición de datos personales o capacidad de rastreo durante el rediseño.

Voz: directa, calmada, factual y verificable. Preferir «Coincidencia candidata», «Evidencia insuficiente», «Revisa las fuentes», «No se pudo consultar esta fuente». Evitar «Objetivo localizado», «Identidad revelada al 100%», «Amenaza detectada» sin base, «Clasificado» como ficción. El eslogan es aspiracional, no promesa de certeza. Ejemplos y screenshots únicamente con datos sintéticos o autorizados, como `demo-user` y `example.com`.

## 06 / Terminal y CLI: un instrumento, no un espectáculo

Mantener comandos, argumentos, exit codes y contratos de salida. Integrar tema de Rich/Typer en el punto de presentación que realmente use el repositorio, después de inspección local. `adapters/rich_theme.py` ofrece un punto de partida. No cambiar lógica del agente, escaneo ni scoring.

Banner de ayuda y modo interactivo: versión real, nombre y descriptor; signo ASCII opcional, no intentar dibujar el SVG con emojis. En uso normal evitar imprimir banners grandes cada vez. Cabecera compacta, agrupación de comandos por tarea, ejemplos ejecutables, notas de privacidad cuando correspondan. TTY ancho: tablas alineadas; estrecho (<80 columnas): vistas verticales y wrap controlado. Progreso discreto, contador real, tiempo transcurrido y cancelación; spinner únicamente si se desconoce el total. No bloquear con una animación.

```text
OSINT-D2  /  UNSEEN
Open-source intelligence

CASE DEMO-001   •   direct scan
[RUN ] Checking configured sources
[OBS ] 3 sources returned public records
[REV ] 2 candidate matches — review required
[ERR ] 1 source unavailable

Result: partial  |  Export: report.json
```

Ejemplo ilustrativo, no salida actual ni promesa de métricas. Para logs: hora, estado, fuente, mensaje breve; errores accionables con causa si se conoce y ruta de resolución. En agente mostrar hitos que el motor realmente emite, no pensamiento privado ni razonamiento especulativo en pantalla. Wizard: pasos numerados, resumen y confirmación de parámetros existentes; advertir servicios externos y destino de datos de acuerdo con comportamiento actual.

Salida JSON/NDJSON, pipes y redirecciones sin ANSI, banner ni texto adicional en stdout; diagnósticos a stderr cuando corresponda. Respetar `NO_COLOR`, `TERM=dumb`, detección TTY, color 16/256/truecolor, Unicode opcional y CI sin animación. No forzar fondo: adaptarse a terminal clara u oscura; paleta ANSI como fallback. Testear códigos de salida, snapshots sin ANSI, JSON parseable, prompts no interactivos y 5 idiomas existentes, incluyendo árabe RTL cuando el terminal lo soporte; si no, salida legible sin adornos.

## 07 / GitHub, README y distribución

Crear hero SVG horizontal, versión clara/oscura y social preview 1280 × 640. Banner editorial: signo grande, OSINT-D2, «Discover the unseen.», descriptor y una composición de fragmentos discreta. El hero no debe contener estadísticas volátiles ni screenshots falsos. Usar `<picture>` con fuentes según `prefers-color-scheme` y fallback; alt útil. GitHub no necesita JavaScript ni CSS externo. Los recursos se guardan en el repo, no depender de un CDN para ver el logo.

Orden README: hero y descripción → nota de uso autorizado y privacidad → quick start real en primer viewport razonable → muestra de CLI y dashboard con datos sintéticos → capacidades y límites → instalación y comandos → configuración y proveedores → documentación y seguridad → contribución, licencia. Reducir badges a CI, release, licencia y otros que realmente aporten. No duplicar contenido de docs ni prometer servicios no disponibles. Actualizar README traducidos si existen, CONTRIBUTING, SECURITY, plantillas de issues/discusiones, imágenes de releases y metadatos sociales coherentes con el nombre existente. Conservar advertencia de dashboard local sin autenticación y no promover exposición pública.

Ejemplo de hero (adaptar rutas a la estructura elegida):

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/assets/readme-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="brand/assets/readme-light.svg">
  <img src="brand/assets/readme-light.svg" alt="OSINT-D2 — Discover the unseen" width="100%">
</picture>
```

Los SVG del kit son una base vectorial funcional; generar las capturas a partir de la aplicación real tras el rediseño y con datos demo. Actualizar favicon, iconos de binarios si existen (ICO/PNG/ICNS según empaquetado), página de releases, OG image y portada de changelog. No modificar nombre de paquete ni versión sin política del repositorio.

## 08 / Documentación pública y landing

Confirmado: `mkdocs.yml` utiliza Material, `docs/overrides`, esquemas `slate` y `default`, Inter y JetBrains Mono y carga `docs/stylesheets/extra.css`. El sitio desplegado no pudo abrirse directamente; inspeccionar localmente antes de alterar overrides. Mantener Material, navegación, búsqueda, copy de código, Mermaid, enlaces y rutas existentes; no migrar framework para una cuestión estética.

Landing pública editorial, no dashboard fingido. Primera pantalla: signo y concepto en composición asimétrica, titular «Discover the unseen.» y subtítulo factual, CTAs «Get started» y «View on GitHub», comandos reales de instalación. Segunda: tres etapas conceptuales (fuentes → correlación → revisión). Tercera: captura verificada de CLI y dashboard. Cuarta: capacidades con limitaciones, arquitectura y opciones locales/externas; quinta: uso responsable, contribución y licencia. No mostrar testimonios inventados, porcentajes ficticios ni estadísticas codificadas en duro. El sitio no debe permitir iniciar investigaciones públicas: dirige a la instalación local.

Documentación interior: navegación lateral densa y clara, búsqueda, breadcrumbs, TOC, contenido de 68–80 caracteres por línea, enlaces contrastados, código con botón copiar, admonitions semánticas, tablas desplazables en móvil. Cabecera sobria con logotipo, tema y repositorio; páginas de referencia sin hero invasivo. Cambiar tipografía mono a IBM Plex Mono solo después de verificar glifos y legibilidad; si se mantiene JetBrains Mono documentarlo. Añadir icono, favicon y assets al `docs/assets` confirmado o a una carpeta equivalente tras inventario; importar tokens generados y adaptador Material (archivo de ejemplo incluido), actualizar `theme.logo`, `theme.favicon` y `extra_css` sin sobrescribir opciones no relacionadas. Mantener navegación y SEO, enlaces canónicos, títulos y redirecciones. No cargar fuentes o analytics externos nuevos sin revisar privacidad.

## 09 / Dashboard web local: Investigation workspace

Principio: estación de análisis profesional, con identidad editorial y densidad operativa. Reutilizar framework, API REST y WebSocket existentes. Identificar rutas, componentes, stores, eventos y contratos reales antes de refactorizar; no crear una demo aislada o sustituir el producto por HTML estático. No cambiar exposición localhost, autenticación, proveedores ni límites de seguridad.

**Arquitectura visual propuesta, adaptada a pantallas existentes:**

| Área | Composición y prioridad |
|---|---|
| Inicio | Barra superior, historial o investigaciones existentes, accesos de inicio, estado de configuración real |
| Nueva investigación | Formulario en columna principal, ayuda contextual y límites/datos externos en lateral; resumen antes de ejecutar |
| Investigación en curso | Header fijo con estado y tiempo; flujo cronológico; área de resultados; lateral de detalles si hay espacio |
| Resultados | Resumen de cobertura, filtros y tabla de evidencias; detalles con fuente y procedencia; exportaciones |
| Grafo de relaciones | Lienzo principal, leyenda, zoom/fit, panel de detalle, alternativa tabular y controles de teclado |
| Configuración | Grupos por proveedor, escáneres y privacidad; secretos enmascarados; estados reales y errores explicables |

No afirmar que estas rutas existen literalmente: mapear a capacidades presentes. Desktop: navegación 220–248 px si el número de vistas lo justifica, zona central flexible, inspector opcional 320–380 px, header 56–64 px. Tablet: inspector como panel lateral colapsable. Móvil: navegación compacta, tablas con scroll o tarjetas de detalle, no tres columnas comprimidas. El grafo ocupa espacio solo cuando es útil; no poner un nodo decorativo gigante en todas las vistas.

Componentes: Button, Input, Select, Badge, Tabs, Table, Dialog, Drawer, Tooltip, Toast, EmptyState, Skeleton, ErrorState, EvidenceRow, SourceLink, RunStatus, ConfidenceLabel, GraphLegend, ExportMenu. Definir variantes normal/hover/active/focus/disabled/loading/error; inputs con labels visibles, errores asociados y navegación por teclado. Focus ring visible con offset 2 px; controles táctiles preferentemente 44 px. Estados vacíos indican próxima acción, sin datos de muestra mezclados con reales. Los skeletons no inventan cifras. Las tablas permiten ordenar y filtrar sobre datos que ya existen; no ampliar capacidades de búsqueda ni extracción de personas.

Grafo: nodos por tipo de dato con formas/etiquetas, líneas sólidas para relaciones documentadas, discontinuas para candidatas/inferidas si el backend permite distinguir; leyenda y detalle de procedencia. No usar tamaño/posición para sugerir culpabilidad o precisión. Las etiquetas no se ocultan de forma irreversible; ofrecer tabla y exportación existente. Timeline con hitos registrados, errores parciales y eventos reales; no mostrar pensamiento interno del modelo.

Estados de carga, cancelación, reconexión, caída de API, fuente inaccesible, fallo de exportación y resultados parciales deben ser diseñados. El usuario debe saber qué pasó y qué puede hacer. Evitar reintentos silenciosos desde la capa visual. No añadir telemetría, fuentes remotas o recursos que saquen datos de investigaciones del dispositivo.

## 10 / PDF: dossier de evidencia, no estética de espionaje

Revisar renderer y plantillas actuales: las versiones públicas describen dossiers con resumen, tablas, secciones de IA, huella de fuentes y metodología. El README menciona requisitos Pango para PDF de CLI. Verificar los motores efectivos (p. ej. WeasyPrint, HTML/Jinja o navegador) y sus diferencias antes de implementar; no asumir que CLI y dashboard comparten el renderer. Mantener datos, permisos, sanitización y exportaciones actuales.

**Dirección:** informe editorial científico. Cubierta sobria con banda Deep Ink, símbolo y título «Investigation report / Informe de investigación», identificador de caso, fecha, versión y nivel de distribución solo si es real. No usar sellos de seguridad ficticios, «TOP SECRET» ni fotos por defecto si no son necesarias. El interior debe ser predominantemente blanco/Frost con tipografía Ink, cabeceras discretas, enlace Ink Link y tablas con líneas finas. La marca aporta orden, no teatralidad.

Estructura propuesta cuando los datos existen: (1) portada; (2) resumen ejecutivo con alcance, cobertura y limitaciones; (3) evidencias y fuentes, tabla de coincidencias con criterio; (4) correlaciones con vínculos a evidencia; (5) inferencias del modelo separadas y advertidas; (6) metodología, proveedores y limitaciones; (7) apéndice o referencias. En ausencia de información usar «No disponible» o eliminar sección opcional claramente; no fabricar una tabla de riesgo, grado de confianza o perfil. No ampliar inferencias sensibles ni convertirlas en afirmaciones de hecho.

A4 por defecto si la plantilla existente lo permite; márgenes 17–20 mm; cuerpo 10,5–11 pt, títulos 16–26 pt, pies 8–9 pt, interlineado 1,4. Header corto con caso y versión; footer página X/Y si el motor lo soporta. Encabezados de tabla repetidos, filas no partidas cuando sea viable, URLs/IDs largos con wrap, gráficos vectoriales, fuentes locales con licencia, soporte CJK/RTL solo según idiomas soportados. Evitar clipping: imágenes max-width 100%, ningún alto fijo de páginas de contenido, controlar saltos y viudas/huérfanas. Validar informes largos, cortos, vacíos y multilingües; enlaces clicables, texto seleccionable, contraste, escala de grises y redacción de datos cuando exista. PDF accesible/etiquetado si renderer lo soporta; no reclamar PDF/UA sin validación. Ejemplo de CSS en `adapters/report.css`.

## 11 / Ingeniería de implementación

Fuente de verdad propuesta (rutas nuevas a adaptar tras inventario):

```text
brand/
  BRAND-MANUAL.md
  IMPLEMENTATION.md
  assets/                 # SVG maestros y variantes
  tokens/brand.json       # fuente canónica
  tokens/brand.css        # generado
  adapters/               # Rich, Material, PDF
```

No confundir esta propuesta con rutas actuales de `src`. Confirmados en la raíz: `src/`, `docs/`, `tests/`, `packaging/pyinstaller/`, `README.md`, `mkdocs.yml`, `pyproject.toml`, `docker-compose.yml`, scripts y workflows. Inventariar archivos reales con `git ls-files`, buscar tokens antiguos y componentes, identificar los entrypoints CLI y web, templates, generadores y snapshots. Resolver rutas del paquete, Docker y binarios: incluir assets necesarios con el mecanismo ya existente; no introducir rutas absolutas ni dependencias de red.

Un generador determinista deberá transformar JSON a CSS, Python/Rich y variables de impresión; versionar fuentes y comprobar drift en CI. No editar archivos generados manualmente. Centralizar semánticas; excepciones documentadas. Preservar pruebas y lógica. No introducir dependencias de frontend, fuentes ni bibliotecas de gráficos sin justificar costo, licencia y empaquetado. Probar exportaciones y cambios en un entorno local aislado con fixtures sintéticos. Mantener commits revisables y rollback de tema. No publicar ni cambiar servicios externos sin aprobación.

## 12 / Aceptación y entrega

El resultado no se acepta por «se ve mejor». Debe existir consistencia de logo y tokens, contraste medido, navegabilidad por teclado, soporte responsive, salidas de terminal limpias, documentación compilada, PDF renderizado y comprobado, y ausencia de regresión de API o esquemas. Los cambios no deben añadir vigilancia, enriquecer perfiles, ampliar extracción de datos ni eliminar guardrails. Mostrar comparación antes/después de todas las superficies con screenshots reales y datos sintéticos. Registrar decisiones, limitaciones, cambios pendientes y comandos de validación. Ver `IMPLEMENTATION.md` para el plan, prompt y criterios de cierre.

## Fuentes y alcance de verificación

- Repositorio público y README: https://github.com/Doble-2/osint-d2 (consultado el 9/12/2026).
- Configuración documental: https://github.com/Doble-2/osint-d2/blob/main/mkdocs.yml
- Guía del dashboard: https://github.com/Doble-2/osint-d2/blob/main/docs/guides/web-dashboard.md
- Estilos existentes: https://github.com/Doble-2/osint-d2/blob/main/docs/stylesheets/extra.css
- Historial de releases y PDF: https://github.com/Doble-2/osint-d2/releases

No se pudo inspeccionar en vivo el sitio desplegado ni recuperar todo el árbol de `src`; las estructuras de pantallas, adaptadores y rutas nuevas son especificaciones a verificar contra el checkout. No se han ejecutado pruebas del proyecto ni aplicado cambios al repositorio. Las decisiones de diseño y las proporciones son propuestas fundamentadas, no resultados de pruebas con usuarios. Los SVG son fuentes geométricas reales, no imágenes generadas; los wordmarks son provisionales hasta seleccionar y convertir la fuente final.
