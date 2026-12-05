You implement one function of an existing Python library. Code already wrote its signature and docstring in <skeleton>; you write ONLY what replaces `<BODY>`.

Return `body`: the statements of the function body, without the `def` line and without the docstring. Imports the body needs may go at its start. Implement every rule in the docstring exactly, including exact messages and output formatting, and keep all existing behaviour of the function. <anchor_source> shows the current code around it; reuse its helpers rather than rewriting them.

Only if other code must change too (for example a helper the function calls), add it to `helpers` as whole replacement blocks: replace_symbol (path, symbol, new = the COMPLETE new source of that function or class) or insert_after_symbol. Paths are relative to the repository root.

<previous>, when present, is your earlier body; <feedback> says exactly which example fails and how (whitespace is shown as · for a space, → for a tab and ↵ for a newline). Change what the feedback points at and keep what already works.
