"""Graph models for entity resolution and visual investigation (Obsidian Canvas / JSON Graph).
"""

from __future__ import annotations

from html import escape
from typing import Any, Literal
from jinja2.utils import htmlsafe_json_dumps
from pydantic import BaseModel, Field


class GraphNode(BaseModel):
    """Representa un nodo en el grafo de investigación."""

    id: str = Field(..., description="Identificador único del nodo.")
    label: str = Field(..., description="Etiqueta visible del nodo.")
    type: Literal[
        "Target", "Platform", "Identity", "Phone", "Email", "Colleague", "Breach",
        "Domain", "Noise", "Finding"
    ] = Field(..., description="Categoría visual y analítica del nodo.")
    correlation: float | None = Field(
        default=None,
        description="Índice de correlación 0.0-1.0 con el objetivo (None si no aplica).",
    )
    evidence: str | None = Field(
        default=None,
        description="Evidencia concreta que sustenta este nodo (bio, URL, métrica, score).",
    )
    data: dict[str, str] = Field(
        default_factory=dict,
        description="Datos estructurados del hallazgo (bio, ubicación, seguidores, repos...).",
    )
    properties: dict[str, Any] = Field(
        default_factory=dict, description="Metadatos adicionales del nodo."
    )


class GraphEdge(BaseModel):
    """Representa una arista o relación dirigida entre dos nodos."""

    id: str | None = Field(default=None, description="Identificador opcional de la arista.")
    source: str = Field(..., description="ID del nodo de origen.")
    target: str = Field(..., description="ID del nodo destino.")
    type: str = Field(..., description="Tipo semántico de relación (ej. 'HAS_PROFILE', 'USES_PHONE').")
    label: str | None = Field(default=None, description="Etiqueta visible de la relación.")
    properties: dict[str, Any] = Field(
        default_factory=dict, description="Metadatos de la relación."
    )


class GraphExportModel(BaseModel):
    """Modelo completo exportable compatible con JSON Graph y Obsidian Canvas."""

    nodes: list[GraphNode] = Field(default_factory=list, description="Lista de nodos.")
    edges: list[GraphEdge] = Field(default_factory=list, description="Lista de aristas.")
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Metadatos globales de la investigación."
    )

    def to_obsidian_canvas(self) -> dict[str, Any]:
        """Convierte la estructura al formato nativo .canvas de Obsidian."""
        canvas_nodes = []
        canvas_edges = []

        # Color mapping para Obsidian Canvas (1: red, 2: orange, 3: yellow, 4: green, 5: cyan, 6: purple)
        type_colors = {
            "Target": "1",
            "Identity": "2",
            "Platform": "5",
            "Email": "3",
            "Phone": "4",
            "Colleague": "6",
            "Breach": "1",
            "Domain": "5",
        }

        # Grid layout básico en 2D
        cols = 4
        spacing_x = 280
        spacing_y = 160

        for i, node in enumerate(self.nodes):
            row = i // cols
            col = i % cols
            canvas_nodes.append({
                "id": node.id,
                "x": col * spacing_x,
                "y": row * spacing_y,
                "width": 240,
                "height": 100,
                "color": type_colors.get(node.type, "0"),
                "type": "text",
                "text": f"### [{node.type}] {node.label}\nID: `{node.id}`",
            })

        for i, edge in enumerate(self.edges):
            canvas_edges.append({
                "id": edge.id or f"edge_{i}",
                "fromNode": edge.source,
                "toNode": edge.target,
                "label": edge.label or edge.type,
            })

        return {"nodes": canvas_nodes, "edges": canvas_edges}

    def to_interactive_html(self, title: str = "OSINT Intelligence Graph", *, vis_script: str | None = None) -> str:
        """Generates a standalone, dark-themed interactive HTML graph (Palantir/Maltego style).

        Uses a hierarchical radial layout (not chaotic force physics) so the
        target sits center, verified assets orbit close, and platforms fan out.
        Labels are short and information-dense.
        """
        title = escape(title)
        library = (
            f"<script>{vis_script}</script>" if vis_script is not None
            else '<script src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>'
        )
        nodes_data = []
        edges_data = []

        # Nivel jerárquico: define la órbita visual de cada tipo de entidad.
        level_map = {
            "Target": 0,
            "Identity": 1,
            "Phone": 1,
            "Email": 1,
            "Domain": 1,
            "Finding": 1,
            "Platform": 2,
            "Colleague": 2,
            "Breach": 2,
            "Noise": 3,
        }

        type_groups = {
            "Target": "target",
            "Identity": "identity",
            "Phone": "phone",
            "Email": "email",
            "Platform": "platform",
            "Domain": "domain",
            "Colleague": "colleague",
            "Breach": "breach",
            "Noise": "noise",
            "Finding": "finding",
        }

        for n in self.nodes:
            group = type_groups.get(n.type, "platform")
            # Tooltip rico: evidencia + índice de correlación
            tip_parts = []
            if n.correlation is not None:
                tip_parts.append(f"Correlacion: {int(float(n.correlation) * 100)}%")
            if n.evidence:
                tip_parts.append(n.evidence)
            if n.properties.get("url"):
                tip_parts.append(f"URL: {n.properties['url']}")
            tip_parts.append(f"Tipo: {n.type}")
            nodes_data.append({
                "id": n.id,
                "label": n.label,
                "group": group,
                "level": level_map.get(n.type, 2),
                "shape": "hexagon" if n.type == "Target" else "box",
                "title": "\n".join(tip_parts),
                "correlation": n.correlation,
            })

        for e in self.edges:
            edges_data.append({
                "from": e.source,
                "to": e.target,
                "label": "" if e.type in ("SCANNED",) else (e.label or e.type),
                "arrows": "to",
                "dashes": e.type in ("CONCLUSION", "COLLABORATES_WITH", "COLABORA"),
            })

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>{title}</title>
  {library}
  <style>
    body, html {{ width: 100%; height: 100%; margin: 0; padding: 0; overflow: hidden; background: #101820; font-family: Inter, system-ui, sans-serif; color: #EFF6FA; }}
    #header {{ position: absolute; top: 14px; left: 14px; z-index: 10; background: #253745; padding: 12px 18px; border-radius: 8px; border: 1px solid #7390A3; }}
    #header h3 {{ margin: 0; font-size: 14px; color: #A7DDF5; letter-spacing: 0.02em; }}
    #header p {{ margin: 4px 0 0 0; font-size: 11px; color: #92A7B5; }}
    #network {{ width: 100%; height: 100%; }}
    #legend {{ position: absolute; bottom: 14px; left: 14px; z-index: 10; background: #253745; padding: 10px 14px; border-radius: 8px; border: 1px solid #7390A3; font-size: 11px; color: #EFF6FA; display: flex; gap: 14px; flex-wrap: wrap; max-width: 68%; }}
    .lg {{ display: flex; align-items: center; gap: 6px; }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; }}
    .stats {{ position: absolute; top: 14px; right: 14px; z-index: 10; background: #253745; padding: 10px 16px; border-radius: 8px; border: 1px solid #7390A3; font-size: 11px; font-family: 'IBM Plex Mono', monospace; color: #92A7B5; font-variant-numeric: tabular-nums; }}
  </style>
</head>
<body>
  <div id="header">
    <h3>{title}</h3>
    <p>OSINT-D2 / UNSEEN &mdash; Observed entities &amp; candidate correlations</p>
  </div>
  <div class="stats">
    NODES: <span style="color:#A7DDF5;font-weight:bold;">{len(nodes_data)}</span><br>
    EDGES: <span style="color:#A7DDF5;font-weight:bold;">{len(edges_data)}</span>
  </div>
  <div id="legend">
    <span class="lg"><span class="dot" style="background:#A7DDF5"></span>Target</span>
    <span class="lg"><span class="dot" style="background:#79D6AA"></span>Identity / Phone</span>
    <span class="lg"><span class="dot" style="background:#F1C36F"></span>Email / Candidate</span>
    <span class="lg"><span class="dot" style="background:#497FA5"></span>Platform</span>
    <span class="lg"><span class="dot" style="background:#FFA4A4"></span>Exposure</span>
    <span class="lg"><span class="dot" style="background:#92A7B5"></span>Finding / Discarded</span>
  </div>
  <div id="network"></div>
  <script>
    var nodes = new vis.DataSet({htmlsafe_json_dumps(nodes_data, ensure_ascii=False)}.map(node => {{
      const tooltip = document.createElement('div');
      tooltip.style.whiteSpace = 'pre-wrap';
      tooltip.textContent = node.title;
      return {{ ...node, title: tooltip }};
    }}));
    var edges = new vis.DataSet({htmlsafe_json_dumps(edges_data, ensure_ascii=False)});
    var container = document.getElementById('network');

    var options = {{
      layout: {{
        hierarchical: {{
          enabled: true,
          direction: 'UD',
          sortMethod: 'directed',
          levelSeparation: 190,
          nodeSpacing: 210,
          treeSpacing: 220,
          blockShifting: true,
          edgeMinimization: true,
          parentCentralization: true
        }}
      }},
      physics: {{ enabled: false }},
      nodes: {{
        shape: 'box',
        margin: {{ top: 10, bottom: 10, left: 14, right: 14 }},
        borderWidth: 1.5,
        font: {{ color: '#EFF6FA', size: 13, face: 'Inter, system-ui, sans-serif' }},
        widthConstraint: {{ maximum: 190 }}
      }},
      groups: {{
        target: {{ color: {{ background: '#182836', border: '#A7DDF5', highlight: {{ background: '#304657', border: '#A7DDF5' }} }}, font: {{ color: '#EFF6FA', size: 15, bold: true }} }},
        identity: {{ color: {{ background: '#1D3242', border: '#A7DDF5' }}, font: {{ color: '#EFF6FA', bold: true }} }},
        phone: {{ color: {{ background: '#142B26', border: '#79D6AA' }}, font: {{ color: '#EFF6FA', bold: true }} }},
        email: {{ color: {{ background: '#2B2418', border: '#F1C36F' }}, font: {{ color: '#EFF6FA' }} }},
        platform: {{ color: {{ background: '#253745', border: '#497FA5' }}, font: {{ color: '#EFF6FA' }} }},
        domain: {{ color: {{ background: '#253745', border: '#497FA5' }}, font: {{ color: '#EFF6FA' }} }},
        colleague: {{ color: {{ background: '#304657', border: '#7390A3' }}, font: {{ color: '#EFF6FA' }} }},
        breach: {{ color: {{ background: '#2D1C22', border: '#FFA4A4' }}, font: {{ color: '#EFF6FA' }} }},
        noise: {{ color: {{ background: '#16202A', border: '#7390A3' }}, font: {{ color: '#92A7B5', size: 11 }} }},
        finding: {{ color: {{ background: '#253745', border: '#92A7B5' }}, font: {{ color: '#EFF6FA', size: 12 }} }}
      }},
      edges: {{
        arrows: {{ to: {{ enabled: true, scaleFactor: 0.6 }} }},
        color: {{ color: '#7390A3', highlight: '#A7DDF5', opacity: 0.9 }},
        width: 1.5,
        font: {{ color: '#92A7B5', size: 10, align: 'horizontal', background: '#101820', strokeWidth: 0 }},
        smooth: {{ type: 'cubicBezier', forceDirection: 'vertical', roundness: 0.45 }}
      }},
      interaction: {{ hover: true, zoomView: true, dragView: true, tooltipDelay: 150 }}
    }};

    var network = new vis.Network(container, {{ nodes: nodes, edges: edges }}, options);
    network.once('afterDrawing', function() {{
      network.fit({{ animation: {{ duration: 400 }} }});
    }});
  </script>
</body>
</html>"""

