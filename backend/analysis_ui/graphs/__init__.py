"""Editable, publication-quality graphs.

``types`` registers every graph type (schema + data preparation);
``mpl`` draws with matplotlib/seaborn and ``r/graphs`` with ggplot2.
"""
from .registry import GRAPHS, render_graph, build_payload, graph_figure  # noqa: F401
from . import types  # noqa: F401  (registers the graph types)
from . import types_modern  # noqa: F401,E402  (SuperPlot, estimation plot, Venn, UpSet, dot matrix)
from . import types_extra  # noqa: F401,E402  (rose plot, MA plot, Manhattan plot, flow diagram)
from . import types_drug  # noqa: F401,E402  (synergy map and surface, spider plot, swimmer plot)
