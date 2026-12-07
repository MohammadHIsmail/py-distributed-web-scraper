from pathlib import Path


# Prompt templates live in the repo (prompts/*.md), not in the code, so they can be read and reviewed.
# The path is relative to the working directory, like migrations/ (the Docker image copies prompts/ to /app).
def load(name: str) -> str:
    return (Path('prompts') / f'{name}.md').read_text(encoding='utf-8')
