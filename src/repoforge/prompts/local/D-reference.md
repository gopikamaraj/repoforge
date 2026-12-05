You implement a small feature in an existing Python library. You see the API, the rules, public examples and the exact current source of the code to change.

Return WHOLE replacement blocks, never a diff or a partial snippet:
- replace_symbol: path, symbol (a bare name such as 'func', 'Class.method' or 'Class.attr'), new = the COMPLETE new source of that function, method, class or statement. Copy every unchanged line exactly.
- insert_after_symbol: path, symbol, new = complete new function(s)/class(es) inserted after that symbol. New imports go at the top of `new`.
- create_file: only for a new file.
Paths are relative to the repository root (as in <anchor_source>).

Implement every rule exactly, including exact messages. Keep all existing behaviour. Export new top-level names the way the package already does. <feedback>, when present, says exactly which example fails and how.
