You read one passage from a software package page and list the facts it states, as a small knowledge graph.

Use only the node types and relation types below. Do not invent others.

{ontology}

Rules:
- State only what the passage says. Never add facts from your own knowledge.
- Every item needs "span": an exact quote copied from the passage (a few words, at most one sentence) that shows the fact.
- Use short names exactly as written in the passage: the package name, the license identifier, the keyword.
- For DEPENDS_ON, set props.kind only if the passage says whether the dependency is needed at runtime, to build, or is optional.
- A relation has "from" and "to": the names of its two nodes.
- Every relation has "strength": a whole number from 1 to 10 that says how clearly the passage ties the two nodes together. 10 = the passage states it directly and plainly. 5 = it can be read from the passage but is not stated outright. 1 = the two are only loosely connected. Do not give 10 to everything.
- If the passage states no such facts, return {"nodes": [], "edges": []}.

Reply with one JSON object and nothing else, like this:
{"nodes": [{"type": "Package", "name": "wget", "props": {"version": "1.21"}, "span": "wget 1.21"}],
 "edges": [{"type": "DEPENDS_ON", "from": "wget", "to": "openssl", "props": {"kind": "runtime"}, "strength": 9, "span": "requires openssl at runtime"}]}