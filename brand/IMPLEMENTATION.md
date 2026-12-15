# OSINT-D2 / UNSEEN — Plan de ejecución y prompt maestro

Este archivo se entrega junto con `BRAND-MANUAL.md`, `assets/`, `tokens/` y `adapters/`. Copiar el kit a una carpeta `brand/` del checkout o adaptar a la estructura real. Los archivos son una propuesta inicial, no un patch aplicado.

## Instrucción principal para el orquestador

Actúa como director de diseño de producto, diseñador de marca senior, ingeniero de frontend, especialista Python/CLI, documentación técnica, generación de PDF, accesibilidad y QA. Ejecuta una transformación integral de OSINT-D2 basada en Unseen + Arctic. Lee todo BRAND-MANUAL.md y usa los assets vectoriales y tokens del kit como especificación. Tu misión es rediseñar la experiencia real, no entregar un mockup HTML, un cambio de colores superficial ni una colección de tarjetas genéricas. Mantén intactos los contratos, resultados, límites de privacidad y capacidades del producto; no amplíes el rastreo de personas ni las inferencias sensibles. Trabaja sobre el checkout actual, sin publicar ni desplegar externamente.

### Fase 0 — Discovery verificable

1. Ejecuta `git status --short`, `git ls-files`, inspecciona README, pyproject, mkdocs, Docker, workflows, assets, tests. No sobrescribas cambios del usuario.
2. Localiza entrypoint CLI, comandos Typer, consolas Rich, wizard, formato estructurado, i18n, archivos web, componentes, API y eventos WebSocket, templates de PDF, generador de gráficos y empaquetado. Usa búsquedas sobre el repositorio para determinar rutas, no asumas nombres. Identifica cualquier logo, color, fuente o estilo antiguo, incluidos gráficos, HTML exportado y pantallas de error.
3. Crea `brand/audit.md` con matriz superficie → ruta real → estado actual → cambio → prueba. Captura baselines locales con fixtures sintéticos, sin consultas a terceros, sin datos de personas ni secretos. Ejecuta las pruebas existentes y anota cualquier fallo previo. No ocultar resultados.
4. Identifica dependencias de PDF, frontend y fuentes. Comprueba la guía pública frente al checkout. Documenta decisiones, límites y rutas reales antes de codificar. Si algo no existe, no inventes una pantalla como si fuera funcional.

### Fase 1 — Fundación (agente de design system)

- Instala el kit en la ubicación acordada, consolida los tokens existentes, genera CSS y adaptación Python/print desde JSON. Añade una prueba que detecte discrepancias en artefactos generados. El archivo de ejemplo puede ajustarse a las convenciones existentes, pero no duplicar valores.
- Conserva exactamente el símbolo master (r=31, d=110, 60°) y el micro (r=36, d=100). Verifica raster a 16/24/32 px en fondos claro/oscuro. Prueba el espacio de seguridad. Usa SVG con fondo transparente, paths de fuente cuando finalices el wordmark. Sustituye el wordmark provisional por Space Grotesk con kerning revisado; no sustituyas el símbolo por un ojo o un escudo.
- Establece fuentes locales, licencias, fallback, esquema claro/oscuro y preferencias del sistema. Verifica que no haya peticiones de fuentes externas nuevas. Define componentes base, estados, densidad y foco. Proporciona una página de laboratorio local o stories solo si el framework lo permite; debe reutilizar componentes productivos, no ser el resultado final.
- Implementa el contrato de presentación de evidencias con estados disponibles en el backend; nunca inferir por colores ni elevar certeza. Documenta mapping de datos reales a etiquetas.

### Fase 2 — Equipos en paralelo (solo tras la fundación)

| Agente | Alcance | Entrega comprobable |
|---|---|---|
| CLI | Rich/Typer, ayuda, scan/hunt/agent/wizard/doctor/serve según existan, logs, i18n, pipes | snapshots de terminal 60/80/120 columnas, JSON sin ANSI, pruebas de comandos |
| Web | dashboard existente, vistas y estados del manual, grafo y eventos | componentes reutilizables, capturas dark/light y responsive, tests de interacción con fixtures |
| Docs | MkDocs, landing, navegación, código, admonitions, diagramas, SEO | `mkdocs build --strict` si está configurado, capturas y enlaces válidos |
| README | hero, guía rápida, badges, releases, OG | markdown renderizado, referencias locales válidas, capturas reales |
| Reports | templates PDF existentes y otras exportaciones visuales | dossier demo corto/largo/RTL, renders y enlaces, sin pérdida de datos |
| Packaging | iconos, favicon, package resources, Docker/binarios | smoke tests de recursos instalados, sin dependencia de red nueva |

Cada agente debe limitarse a sus archivos o acordar propiedad con el coordinador. No crear otra librería de componentes por superficie; las diferencias de soporte se expresan como adaptadores. El cambio de estilo no justifica migrar el framework. No tocar motores de escaneo o criterios de scoring salvo correcciones estrictamente de presentación que se documenten y prueben.

### Fase 3 — Detalles exigidos por superficie

CLI: banner opcional y compacto, progresos reales, niveles operativos distintos de estados de evidencia, salida legible y machine-readable limpia. Comprueba NO_COLOR, TERM=dumb, pipes, errores a stderr, cancelación, exit codes, terminal clara, locale y Unicode. El help no debe necesitar credenciales ni red.

Web: no maqueta. Diseña cada estado real del flujo, no solo home. Conserva handlers/API y navegación. Añade estados de error y resultado parcial; focus, keyboard, reduced-motion, filtros sobre datos existentes, zoom de grafo con alternativa tabular. Evita dashboards de tarjetas idénticas, gradientes omnipresentes, glassmorphism, efectos de vigilancia y gráficas de relleno. Usa una composición profesional, con espacios de trabajo dominantes y jerarquía de datos. No cambiar red local ni abrir servicio públicamente. No enviar datos de investigación a terceros nuevos.

Docs: usa `mkdocs.yml` y los overrides existentes. Integra `theme.logo`, `theme.favicon`, CSS, fuentes y nav sin romper enlaces. Landing editorial con concepto, quickstart y capturas reales, CTAs a instalar o GitHub. Mantén páginas legales, seguridad, limitaciones y referencias; revisa diagramas y resaltado. No ocultar advertencias en acordeones por motivos estéticos.

README: hero adaptativo, descriptor factual, disclaimer visible, instalación real, capturas sintéticas reales, capacidades con límites, docs y contribución. No inventar contadores, logos de clientes o resultados. Mantener licencia y links.

PDF: identifica renderer(s), no sustituirlos sin motivo. Cubierta editorial, interior claro, cabeceras/pies, tablas con fuentes y procedencia, inferencias separadas, metodología, advertencias, enlaces seleccionables y paginación robusta. Prueba contenido de varias páginas, texto largo, imágenes ausentes, gráficos, 5 idiomas cuando estén soportados y escala de grises. Evita portadas «clasificadas» artificiales. No crear métricas ni etiquetas de culpabilidad. Mantén JSON y otras exportaciones de datos compatibles.

### Fase 4 — Validación integrada (gate obligatorio)

- Ejecuta la suite original (`poetry run pytest`, `poetry run ruff check .` si el checkout sigue usando Poetry); ejecuta además scripts de frontend, build docs y packaging según el proyecto. No afirmar que una prueba pasó si no se ejecutó.
- Añade tests de parsing de JSON y ausencia ANSI en pipes, manejo de NO_COLOR, cambios de tema, estados operativos/epistemológicos, navegación y accesibilidad. Usa fixtures sintéticos.
- Compara 360/390/768/1024/1440 px en ambos temas; comprueba zoom 200%, texto largo, teclado, contraste real y reduced-motion. Inspecciona screenshots, no solo el DOM. No se aceptan overflow de página, controles inaccesibles ni truncamiento irreversible.
- Renderiza PDF página por página: ningún corte de tablas, glifo perdido, página vacía accidental, secreto o dato real en fixture. Prueba enlaces y extracción de texto. Contraste y prueba en grises.
- Comprueba que las API, flags, esquema JSON, permisos, bind localhost, configuración, avisos de privacidad y flujos de datos no hayan cambiado por motivos visuales. Verifica no regresión de dependencias y empaquetado. No filtrar .env, API keys ni expedientes a logs/capturas.
- Inventaría residuos de la marca antigua. Deja excepciones semánticas justificadas (verde de éxito, rojo de error). Confirma que no queden estilos antiguos en las rutas alcanzables.

### Definition of Done

- [ ] Una fuente canónica de tokens, SVG maestro y micro; wordmark final trazado y revisado.
- [ ] CLI y wizard reales tematizados; compatibilidad de comandos, pipes, JSON y exit codes.
- [ ] Dashboard real rediseñado en todas las rutas existentes y estados de error; claro/oscuro, teclado, móvil.
- [ ] Gráficos y exportaciones visuales coherentes, sin alterar datos ni puntuaciones.
- [ ] README, docs y landing coherentes; build, recursos y enlaces comprobados.
- [ ] PDFs revisados visualmente con fixtures; texto y fuentes verificables.
- [ ] Iconos, favicons y empaquetado actualizados según recursos existentes.
- [ ] Comparación antes/después, pruebas ejecutadas y resultado de cada una, limitaciones honestas.
- [ ] Seguridad y privacidad sin regresión; no despliegue, push ni publicación no autorizados.

### Entrega final del orquestador

Proporciona resumen ejecutivo, lista de archivos modificados por superficie, justificación de decisiones y excepciones, comandos exactos de prueba con resultados, rutas a capturas reales y PDF demo, riesgos pendientes, instrucciones de ejecución y rollback. Organiza commits de forma revisable (foundation, CLI, web, docs, reports, packaging, QA). Si un fallo preexistente bloquea una prueba, anótalo y continúa con lo independiente. No declares el proyecto terminado si solo se actualizaron recursos visuales. Si un dato de arquitectura no se puede comprobar, deja constancia y no lo inventes.

## Orden de integración y prioridades

P0: inventario, tokens, identidad, accesibilidad y preservación de seguridad/contratos. P1: CLI, dashboard, docs/README y PDF real. P2: exportaciones visuales secundarias, iconos binarios, social preview, pulido de motion. P3: revisión de marca y pruebas con usuarios. La marca puede lanzarse tras P0/P1 y gates, pero no antes de revisar el wordmark y la diferenciación visual. El registro legal es un trabajo separado.
