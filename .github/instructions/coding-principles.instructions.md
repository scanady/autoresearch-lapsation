---
description: "Use for reusable code-quality, naming, and validation rules across languages and project types."
applyTo: "**/*.{ts,tsx,js,jsx,mjs,cjs,py,ipynb,java,sql}"
---

# Coding Principles

- Finish the scoped task. Do not leave new placeholder logic, dead-end paths, or unowned drift in touched code.
- Modernize within scope. Refactor when it improves the touched area, but do not widen a breaking change unless you also update every affected caller.
- Prefer one source of truth for shared logic, types, constants, configuration, and content structures.
- Extract duplicated logic once the same behavior appears in more than one place.
- Delete code that is clearly obsolete after the replacement path is proven.
- Prefer clear, stable naming. Use kebab-case for new file, route, and content-asset names unless a platform convention requires something else.
- Avoid layering names like `new`, `legacy`, or `v2` unless a temporary compatibility bridge is required.
- Validate after each logical unit of work. Start with the cheapest targeted test, build, lint, or typecheck that can fail the change.
- When a rename or shared contract crosses boundaries, update producers and consumers together when feasible.

## Default Execution Rules

- Keep the first fix as local as possible. Escalate to a broader refactor only when the local fix would leave duplication, inconsistency, or repeated breakage behind.
- Reuse the owning module, type, helper, or component before creating a new abstraction.
- In notebooks, keep cells ordered, cohesive, and rerunnable from a clean start.
- Prefer this validation order when available: targeted behavior check, targeted lint or typecheck, then broader build.