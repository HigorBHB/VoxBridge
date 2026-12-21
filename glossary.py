"""Glossário técnico editável do VoxBridge (glossary.json)."""
import json
import re
from pathlib import Path

_PLACEHOLDER = "VXBRGLOSSARY{index}END"


def load_glossary(path):
    """Carrega o glossário; arquivo ausente ou inválido resulta em glossário vazio."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    glossary = {}
    for pair, terms in data.items():
        if pair.startswith("_") or not isinstance(terms, dict):
            continue
        glossary[pair] = {
            str(source): str(target)
            for source, target in terms.items()
            if str(source).strip() and str(target).strip()
        }
    return glossary


def protect_terms(text, source, target, glossary):
    """Substitui termos do glossário por marcadores antes de traduzir.

    Retorna (texto_protegido, {marcador: forma_preferida}). Termos mais
    longos têm prioridade e a busca ignora maiúsculas/minúsculas.
    """
    terms = glossary.get(source + "-" + target, {})
    replacements = {}
    protected = text
    for term in sorted(terms, key=len, reverse=True):
        pattern = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE)
        def _replace(match, term=term):
            marker = _PLACEHOLDER.format(index=len(replacements))
            replacements[marker] = terms[term]
            return marker
        protected = pattern.sub(_replace, protected)
    return protected, replacements


def restore_terms(text, replacements):
    """Restaura a forma preferida dos termos após a tradução."""
    restored = text
    for marker, preferred in replacements.items():
        restored = restored.replace(marker, preferred)
        restored = restored.replace(marker.lower(), preferred)
    return restored
