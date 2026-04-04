import ast


def chunk_code(code):
    try:
        tree = ast.parse(code)
        chunks = []
        lines = code.split("\n")

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                start = node.lineno - 1
                end = node.end_lineno
                content = "\n".join(lines[start:end])

                if len(content.strip()) > 20:
                    chunks.append(content)

        return chunks or fallback(code)
    except:
        return fallback(code)


def fallback(code):
    lines = code.split("\n")
    return ["\n".join(lines[i:i+50]) for i in range(0, len(lines), 50)]
