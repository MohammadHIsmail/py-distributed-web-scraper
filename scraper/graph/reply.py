from scraper.graph.ontology import Extraction, Ontology, validate_extraction
from scraper.rag.citations import parse_answer

# Relations that only code creates (from the page's own data), so the model may not claim them.
CODE_ONLY = {'AVAILABLE_ON', 'SAME_PROJECT_AS', 'LINKS_TO'}


# The ontology as plain text for the prompt, so the model sees exactly what the validator will accept.
def render_ontology(ontology: Ontology) -> str:
    lines = ['Node types:']
    for name, spec in ontology.node_types.items():
        props = ', '.join(spec.get('properties') or []) or 'none'
        lines.append(f'- {name} (properties: {props})')
    lines.append('Relation types:')
    for name, spec in ontology.edge_types.items():
        if name in CODE_ONLY:
            continue
        props = spec.get('properties') or {}
        extra = ''.join(f'; property {k} must be one of {v}' for k, v in props.items())
        lines.append(f'- {name}: {spec["from"]} -> {spec["to"]}{extra}')
    return '\n'.join(lines)


# Reads the model's reply (raises AnswerFormatError if it is not JSON) and validates it against the
# ontology and the passage. Relations that only code may create are rejected with a reason.
def process_reply(text: str, passage: str, ontology: Ontology) -> Extraction:
    raw = parse_answer(text)
    edges, rejected = [], []
    for edge in raw.get('edges') if isinstance(raw.get('edges'), list) else []:
        if isinstance(edge, dict) and edge.get('type') in CODE_ONLY:
            rejected.append(
                {'item': edge, 'reason': f'{edge["type"]} is created by code, not by the model'}
            )
        else:
            edges.append(edge)
    raw = {'nodes': raw.get('nodes') if isinstance(raw.get('nodes'), list) else [], 'edges': edges}
    out = validate_extraction(raw, passage, ontology)
    out.rejected.extend(rejected)
    return out
