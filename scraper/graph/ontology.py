from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from scraper.graph.normalize import clean, squeeze

# graph/ontology.yml, found from this file's place (the Docker image copies graph/ next to scraper/).
ONTOLOGY_PATH = Path(__file__).resolve().parents[2] / 'graph' / 'ontology.yml'


@dataclass(frozen=True)
class Ontology:
    node_types: dict
    edge_types: dict


def load(path: Path = ONTOLOGY_PATH) -> Ontology:
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    return Ontology(data['node_types'], data['edge_types'])


# The shape the model must return. Items are validated one by one, so one bad item does not
# throw away the good ones.
class RawNode(BaseModel):
    model_config = ConfigDict(extra='ignore')
    type: str
    name: str = Field(min_length=1)
    props: dict = Field(default_factory=dict)
    span: str = Field(min_length=1)


class RawEdge(BaseModel):
    model_config = ConfigDict(extra='ignore', populate_by_name=True)
    type: str
    src: str = Field(alias='from', min_length=1)
    dst: str = Field(alias='to', min_length=1)
    props: dict = Field(default_factory=dict)
    span: str = Field(min_length=1)
    strength: object = None  # 1 to 10, as the prompt defines it; anything else counts as not given


@dataclass
class Extraction:
    nodes: list[dict] = field(default_factory=list)
    edges: list[dict] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)


# The model's strength score as a whole number from 1 to 10, or None when it gave none or gave a non-number.
# A number outside the range is moved to the nearest end: the model did try to rate the relation.
def clean_strength(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        number = round(float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return None
    return min(10, max(1, number))


# The span has to be a real quote from the chunk (ignoring spacing and case): this is the provenance.
def span_in(span: str, text: str) -> bool:
    return ' '.join(span.split()).casefold() in ' '.join(text.split()).casefold()


def check_props(props: dict, allowed: dict | None) -> str | None:
    allowed = allowed or {}
    for key, value in props.items():
        if key not in allowed:
            return f'property {key!r} is not allowed'
        if isinstance(allowed[key], list) and value not in allowed[key]:
            return f'{key}={value!r} is not one of {allowed[key]}'
    return None


# Validates what the model returned against the ontology and the chunk. Everything that is not valid is
# listed in `rejected` with a reason, so it can be logged. Edge endpoints get their node types from the
# ontology, so a missing endpoint node is created from the edge itself.
def validate_extraction(raw: object, chunk_text: str, ontology: Ontology) -> Extraction:
    out = Extraction()
    if not isinstance(raw, dict):
        out.rejected.append({'item': raw, 'reason': 'reply is not a JSON object'})
        return out
    nodes: dict[tuple[str, str], dict] = {}

    def add_node(node_type: str, name: str, props: dict, span: str) -> None:
        key = (node_type, squeeze(name, node_type != 'Package'))
        nodes.setdefault(
            key, {'type': node_type, 'name': clean(name), 'props': props, 'span': span}
        )

    for item in raw.get('nodes') or []:
        try:
            node = RawNode.model_validate(item)
        except ValidationError as exc:
            out.rejected.append({'item': item, 'reason': f'invalid node: {exc.errors()[0]["msg"]}'})
            continue
        spec = ontology.node_types.get(node.type)
        if spec is None:
            out.rejected.append({'item': item, 'reason': f'unknown node type {node.type!r}'})
        elif not span_in(node.span, chunk_text):
            out.rejected.append({'item': item, 'reason': 'span is not in the chunk'})
        elif bad := check_props(node.props, {p: None for p in spec.get('properties', [])}):
            out.rejected.append({'item': item, 'reason': bad})
        else:
            add_node(node.type, node.name, node.props, node.span)
    for item in raw.get('edges') or []:
        try:
            edge = RawEdge.model_validate(item)
        except ValidationError as exc:
            out.rejected.append({'item': item, 'reason': f'invalid edge: {exc.errors()[0]["msg"]}'})
            continue
        spec = ontology.edge_types.get(edge.type)
        if spec is None:
            out.rejected.append({'item': item, 'reason': f'unknown edge type {edge.type!r}'})
        elif not span_in(edge.span, chunk_text):
            out.rejected.append({'item': item, 'reason': 'span is not in the chunk'})
        elif bad := check_props(edge.props, spec.get('properties')):
            out.rejected.append({'item': item, 'reason': bad})
        else:
            add_node(spec['from'], edge.src, {}, edge.span)
            add_node(spec['to'], edge.dst, {}, edge.span)
            out.edges.append(
                {
                    'type': edge.type,
                    'src': clean(edge.src),
                    'dst': clean(edge.dst),
                    'props': edge.props,
                    'span': edge.span,
                    'strength': clean_strength(edge.strength),
                }
            )
    out.nodes = list(nodes.values())
    return out
