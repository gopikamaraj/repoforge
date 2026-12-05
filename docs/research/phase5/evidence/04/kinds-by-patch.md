# Which kinds produced which patches (Stage 4 ladder, final sessions)

Each accepted advisor patch is a bundle; its parts are listed as kind @ site. Source: `04/ladder/<spec>/pipeline.json` (`reference.advisor.winner`, `mutants[].advisor.winner`).

| Spec | Patch | Rung | Parts (kind @ site) | Compiles | Questions | In the contract |
|---|---|---|---|---|---|---|
| variadic-min | reference | bundle | new-kwarg @ Argument.__init__ + check-attr @ Parameter.process_value | 8 | 3 | reference |
| variadic-min | m2-shift-boundary-files-min-min | bundle | new-kwarg @ Argument.__init__ + check-attr @ Parameter.process_value | 5 | 0 | yes |
| variadic-min | m3-drop-validate-files-min | bundle | new-kwarg @ Argument.__init__ | 1 | 0 | yes |
| variadic-min | m4-alter-error-field-too-few-msg-limit | bundle | new-kwarg @ Argument.__init__ + check-attr @ Parameter.process_value | 5 | 0 | yes |
| variadic-min | m5-alter-error-field-too-few-msg-count | bundle | new-kwarg @ Argument.__init__ + check-attr @ Parameter.process_value | 5 | 0 | yes |
| count-cap | reference | bundle | new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value | 6 | 3 | reference |
| count-cap | m2-shift-boundary-v-max-max | bundle | new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value | 5 | 0 | yes |
| count-cap | m3-drop-validate-v-max | deterministic | (no advisor patch) | | | yes |
| value-pattern | reference | bundle | new-kwarg @ Parameter.__init__ + check-attr @ Parameter.process_value | 7 | 2 | reference |
| value-pattern | m2-drop-validate-c-pat | bundle | new-kwarg @ Parameter.__init__ | 1 | 0 | yes |
| value-pattern | m3-alter-error-field-no-match-msg-value | bundle | new-kwarg @ Parameter.__init__ + check-attr @ Parameter.process_value | 5 | 0 | yes |
| argument-lowercase | reference | bundle | new-kwarg @ Argument.__init__ + transform-attr @ Parameter.process_value | 5 | 3 | reference |
| argument-lowercase | m2-drop-transform-c-low | bundle | new-kwarg @ Argument.__init__ | 1 | 0 | yes |
| argument-lowercase | m3-alter-transform-c-low | bundle | new-kwarg @ Argument.__init__ + transform-attr @ Parameter.type_cast_value | 5 | 0 | yes |
| strip-length | reference | bundle | new-kwarg @ Option.__init__ + new-kwarg @ Option.__init__ + transform-attr @ Option.process_value + check-attr @ Option.process_value | 10 | 4 | reference |
| strip-length | m2-shift-boundary-u-len-min | bundle | new-kwarg @ Option.__init__ + new-kwarg @ Option.__init__ + transform-attr @ Parameter.type_cast_value + check-attr @ Parameter.process_value | 9 | 0 | yes |
| strip-length | m3-drop-validate-u-len | bundle | new-kwarg @ Option.__init__ + new-kwarg @ Option.__init__ + transform-attr @ Parameter.type_cast_value | 5 | 0 | yes |
| strip-length | m4-drop-transform-u-strip | bundle | new-kwarg @ Option.__init__ + new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value | 5 | 0 | yes |
| strip-length | m5-alter-transform-u-strip | bundle | new-kwarg @ Option.__init__ + new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value + transform-attr @ Parameter.type_cast_value | 9 | 0 | yes |
| strip-length | m6-alter-error-field-too-short-msg-limit | bundle | new-kwarg @ Option.__init__ + new-kwarg @ Option.__init__ + transform-attr @ Parameter.type_cast_value + check-attr @ Parameter.process_value | 9 | 0 | no (not killed / not chosen) |
| max-value | reference | bundle | new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value + help-append @ Option.get_help_record | 25 | 4 | reference |
| max-value | m2-shift-boundary-w-max-max | bundle | new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value + help-append @ Option.get_help_record | 9 | 0 | yes |
| max-value | m3-drop-validate-w-max | deterministic | (no advisor patch) | | | yes |
| max-value | m4-drop-help-fragment-help-max | bundle | new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value | 5 | 0 | yes |
| max-value | m5-alter-help-template-help-max | bundle | new-kwarg @ Option.__init__ + check-attr @ Parameter.process_value + help-append @ Option.get_help_record | 9 | 0 | yes |

23 advisor patches; parts by kind: new-kwarg 29, check-attr 17, transform-attr 7, help-append 3
