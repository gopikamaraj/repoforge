# Changelog range measure: selection and labelling rules (written before labelling)

**What this measures:** how much of click's own feature work, as its changelog records it, falls inside the kinds of task the round-2 generator can produce. It is a range measure, **not a realism proof**.

**The labels are written by the Claude Code session running round 2** (the person rung). Nothing about them is automatic.

## Selection (made by code, `scripts/research/sg2_changelog.py`)

- **Source:** `CHANGES.md` at the pin (`cf19179e`), sections `## Version 8.0.0` through `## Version 8.5.1`.
  - The prompt names `CHANGES.rst`; at the pin the file is `CHANGES.md`.
- **Entries:** one entry per top-level bullet (`- `), with its continuation lines joined.
- **A new-feature entry** is one whose text, after any leading markup:
  - starts with *Add*, *Allow*, *Support*, *New*, *Introduce* or *Expose*, in any inflection or case;
  - or contains *new parameter*, *new option*, *new argument* or *new keyword*.
  - Everything else (fixes, deprecations, removals, documentation, typing, packaging) is out of scope for this measure.

## Labels (per selected entry)

1. **surface:** where the behaviour is declared or lives.
   - `parameter-keyword`: a keyword on `Option`, `Argument` or `Parameter`.
   - `type-keyword`: a keyword on a builtin `ParamType` subclass.
   - `new-type`: a new ParamType.
   - `command`: a Command, Group or decorator setting.
   - `context`: a Context or `context_settings` key.
   - `help-output`: help or usage formatting.
   - `shell-completion`, `testing` (CliRunner), `termui` (prompt, echo, style, progress bar), `utils` (`open_file` and similar), `typing-api` (a public helper or attribute), `other`.
2. **op family:** the IR op family the behaviour needs, or `none` if the IR has no op for it.
   - The families: transform, validate (range, length, regex, one_of, required), parse, accumulate, conflict, require_together, resolve_precedence, activate, help_fragment, help_option, declare_check, merge, record_state, prompt, extension.
3. **range verdict:**
   - `in range`: the round-2 enumerator can produce a shape of the same kind, meaning the same surface class (parameter-keyword, or type-keyword on Path or Choice) and the same catalogue rule kind: lower, strip, clamp, a range, length or pattern check, or a help item.
   - `needs a new op`: the surface is one the generator has, but the behaviour needs an op or op variant the catalogue lacks.
   - `out of range`: the surface itself is not generated.
4. **reason** (for anything not in range): one short phrase.

A label is judged from the entry text only. When an entry is ambiguous, it is labelled on its most direct reading, and the ambiguity is noted.
