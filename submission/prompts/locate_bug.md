# Phase Directive: Bug Localization & Code Graph Traversal

Your current goal is to pinpoint the exact file, class, and line numbers responsible for the reported defect.

## Instructions:
1. **Query Embeddings**: Call `search_similar_code(query="<error or concept>", repo_name="<repo>")` to get the top 5 relevant symbols.
2. **Trace Graph Callers**: For the most relevant symbol, call `get_code_neighbors(node="<symbol>")` to inspect who calls it and what dependencies it touches.
3. **Inspect Code**: Call `read_file` only on the identified function or class body.
4. Once you have identified the root cause and line numbers, hand off the context to the Coder sub-agent.
