# Stage 4 — fitting targets into the world

The model picks each target's domains by id, from the README and a sample of public names. Per capability, it gives a verdict (full / partial / absent) citing symbol ids from a code-made candidate list. The mechanical checks (public name, parameter, source grep, docs mention) always run. **Rules (WC-D10, WC-D13):**

- `full`/`partial` needs a cited symbol that exists in the study at the pin.
- `absent` needs every check to find nothing, with at least one searched term from peer evidence.
- When the two disagree and the mechanical checks have a result, the mechanical result wins and the disagreement is counted.

**Blind repository:** chosen by `world/blind.py` with seed 20261201, after Stage 3 was frozen, from 46 applications in domains no hackathon repository belongs to: **app:csharp:entity-framework-core** (c#).

| Target | Domains (model) | Symbols | Fitted | full | partial | absent | undetermined | Disagreements |
|---|---|---|---|---|---|---|---|---|
| click 8.5.1 (`cf19179e`), the existing pin | dom:command-line-parsing | 624 | 72 | 39 | 2 | 12 | 19 | 19 |
| zod v4.6.7 (`b500a2ee`), its latest release tag | dom:schema-data-validation, dom:json-parsing-and-serialisation | 2791 | 97 | 21 | 25 | 12 | 39 | 49 |
| entity-framework-core (`3f1e6b1e`), the blind repository | dom:orm-object-relational-mapping; also proposed a new domain `database-migration` | 10455 | 29 | 6 | 6 | 5 | 12 | 13 |
| click 7.1.2 (`1784558e`), Stage 8's back-test pin | dom:command-line-parsing (given: click's choice at 8.5.1) | 423 | 72 | 36 | 5 | 14 | 17 | 19 |

The zod study is lexical (WC-D5). `undetermined` means no edge: the checks had no peer term, and the model gave no verdict backed by a symbol.

## click 8.5.1 (`cf19179e`), the existing pin

| Capability | Model | Final | Evidence or checks | Disagreement |
|---|---|---|---|---|
| Combine multiple argument validation rules | absent | absent | public-name `MatchAll`: 0; parameter `MatchAll`: 0; source-grep `\b(?:MatchAll|match_all)\b`: 0; docs-mention `\b(?:MatchAll|match\ all|match_all)\`: 0 |  |
| Customize documentation output via callbacks | absent | absent | public-name `linkHandler`: 0; parameter `linkHandler`: 0; source-grep `\b(?:linkHandler|link_handler)\b`: 0; docs-mention `\b(?:link\ handler|linkHandler|link_`: 0 |  |
| Customize rendered command links | absent | absent | public-name `linkHandler`: 0; parameter `linkHandler`: 0; source-grep `\b(?:linkHandler|link_handler)\b`: 0; docs-mention `\b(?:link\ handler|linkHandler|link_`: 0 |  |
| Default file completion for arguments | partial | absent | public-name `ValidArgsFunction`: 0; parameter `ValidArgsFunction`: 0; source-grep `\b(?:ValidArgsFunction|valid_args_fu`: 0; docs-mention `\b(?:ValidArgsFunction|valid\ args\ `: 0 | yes |
| Disable all completion descriptions | absent | absent | public-name `CompletionOptions`: 0; parameter `CompletionOptions`: 0; source-grep `\b(?:CompletionOptions|completion_op`: 0; docs-mention `\b(?:CompletionOptions|completion\ o`: 0 |  |
| Enabling suggestions for mistyped inputs | full | absent | public-name `ArgumentParser`: 0; parameter `ArgumentParser`: 0; source-grep `\b(?:ArgumentParser|argument_parser)`: 0; docs-mention `\b(?:ArgumentParser|argument\ parser`: 0 | yes |
| Enforce mandatory individual flags | full | absent | public-name `MarkFlagRequired`: 0; parameter `MarkFlagRequired`: 0; source-grep `\b(?:MarkFlagRequired|mark_flag_requ`: 0; docs-mention `\b(?:MarkFlagRequired|mark\ flag\ re`: 0 | yes |
| Flag value file completion with extensions | absent | absent | public-name `ValidArgsFunction`: 0; parameter `ValidArgsFunction`: 0; source-grep `\b(?:ValidArgsFunction|valid_args_fu`: 0; docs-mention `\b(?:ValidArgsFunction|valid\ args\ `: 0 |  |
| Prepend content to rendered files | absent | absent | public-name `filePrepender`: 0; parameter `filePrepender`: 0; source-grep `\b(?:filePrepender|file_prepender)\b`: 0; docs-mention `\b(?:file\ prepender|filePrepender|f`: 0 |  |
| Reporting errors during argument creation or usage | full | absent | public-name `ArgumentError`: 0; parameter `ArgumentError`: 0; source-grep `\b(?:ArgumentError|argument_error)\b`: 0; docs-mention `\b(?:ArgumentError|argument\ error|a`: 0 | yes |
| restrict values to custom enums | full | absent | public-name `ValidArgs`: 0; parameter `ValidArgs`: 0; source-grep `\b(?:ValidArgs|valid_args)\b`: 0; docs-mention `\b(?:ValidArgs|valid\ args|valid_arg`: 0 | yes |
| support foreign enum values | absent | absent | public-name `ValueEnum`: 0; parameter `ValueEnum`: 0; source-grep `\b(?:ValueEnum|value_enum)\b`: 0; docs-mention `\b(?:ValueEnum|value\ enum|value_enu`: 0 |  |
| Accumulating option values through repetition | full | full | `src/click/core.py::Parameter` |  |
| Accumulating repeatable option values | full | full | `src/click/core.py::Parameter` |  |
| Apply custom logic for argument validation | full | full | `src/click/core.py::Parameter` |  |
| Argument type conversion | full | full | `src/click/types.py::ParamType.convert`, `src/click/core.py::Parameter.type_cast_value` |  |
| Assign default values to options | full | full | `src/click/core.py::Parameter`, `src/click/core.py::Option.get_default` |  |
| automatic option name generation | full | full | `src/click/decorators.py::command` |  |
| Boolean flag pair switching | full | full | `src/click/core.py::Option`, `src/click/core.py::Option.is_bool_flag` |  |
| Boolean flag value assignment | full | full | `src/click/core.py::Option`, `src/click/core.py::Option.flag_value` |  |
| Combining multiple short boolean options | full | full | `src/click/core.py::Option` |  |
| Consume multiple command line arguments | full | full | `src/click/core.py::Option`, `src/click/core.py::Command.make_context` |  |
| Convert string inputs to specific types | full | full | `src/click/types.py::ParamType.convert`, `src/click/core.py::Parameter.type_cast_value` |  |
| Custom argument value processing | full | full | `src/click/core.py::Parameter` |  |
| Custom option argument processing | full | full | `src/click/core.py::Parameter` |  |
| custom option name definition | full | full | `src/click/core.py::Option.param_type_name` |  |
| default value in help text | full | full | `src/click/core.py::Option` |  |
| denote optional arguments in help | full | full | `src/click/core.py::Command.format_arguments` |  |
| Directory name completion for flags | full | full | `src/click/types.py::Path.shell_complete` |  |
| Error handling during argument processing | full | full | `src/click/types.py::Choice.get_invalid_choice_message`, `src/click/exceptions.py::BadArgumentUsage`, `src/click/exceptions.py::MissingParameter` |  |
| escape further arguments | full | full | `src/click/core.py::Command.make_context` |  |
| Greedy consumption of option arguments | full | full | `src/click/core.py::Option.consume_value` |  |
| Handle already typed input values | full | full | `src/click/core.py::Parameter.handle_parse_result` |  |
| Handle multiple flags for one parameter | full | full | `src/click/core.py::Option` |  |
| Handling boolean and value options | full | full | `src/click/core.py::Option`, `src/click/core.py::Option.is_bool_flag` |  |
| Handling of unrecognized arguments | full | full | `src/click/core.py::Command.make_context` |  |
| Literal default value assignment | full | full | `src/click/core.py::Parameter` |  |
| Literal default value passing | full | full | `src/click/core.py::Parameter`, `src/click/core.py::Option.get_default` |  |
| Literal non-boolean default passing | full | full | `src/click/core.py::Parameter`, `src/click/core.py::Option.get_default` |  |
| Map flags to specific boolean values | full | full | `src/click/core.py::Option`, `src/click/core.py::Option.flag_activation_value` |  |
| Negative flag pair configuration | full | full | `src/click/core.py::Option` |  |
| Non-boolean flag value substitution | full | full | `src/click/core.py::Option.flag_activation_value`, `src/click/core.py::Option.flag_value` |  |
| Parsing command line strings into objects | full | full | `src/click/core.py::Command.main` |  |
| provide help information | full | full | `src/click/decorators.py::help_option`, `src/click/core.py::Command.get_help`, `src/click/core.py::Context.make_formatter` |  |
| Reporting errors during type conversion | full | full | `src/click/exceptions.py::BadParameter` |  |
| require value for option | full | full | `src/click/core.py::Option` |  |
| Separating consumed options from remaining arguments | full | full | `src/click/core.py::Command.make_context` |  |
| Setting default option values | full | full | `src/click/core.py::Parameter`, `src/click/core.py::Option.get_default` |  |
| Support type narrowing for consumers | full | full | `src/click/types.py::ParamType.convert` |  |
| Validate number of positional arguments | full | full | `src/click/core.py::Argument` |  |
| validate value type | full | full | `src/click/types.py::ParamType.convert`, `src/click/core.py::Parameter.type_cast_value` |  |
| Inheriting arguments from parent parsers | absent | partial | `src/click/_termui_impl.py::ProgressBar.update` | yes |
| Setting default values for processed options | partial | partial | `src/click/core.py::Option.get_default`, `src/click/core.py::Parameter` |  |
| Disable the default completion command | absent | undetermined | public-name `CompletionOptions`: 0; parameter `CompletionOptions`: 0; source-grep `\b(?:CompletionOptions|completion_op`: 0; docs-mention `\b(?:CompletionOptions|completion\ o`: 0 | yes |
| Disable the no-descriptions flag | absent | undetermined | public-name `CompletionOptions`: 0; parameter `CompletionOptions`: 0; source-grep `\b(?:CompletionOptions|completion_op`: 0; docs-mention `\b(?:CompletionOptions|completion\ o`: 0 | yes |
| Enforce exactly one flag from a group | absent | undetermined | public-name `MarkFlagsOneRequired`: 0; parameter `MarkFlagsOneRequired`: 0; source-grep `\b(?:MarkFlagsOneRequired|mark_flags`: 0; docs-mention `\b(?:MarkFlagsOneRequired|mark\ flag`: 0 | yes |
| Generate documentation for a single command | absent | undetermined | public-name `GenRe`: 0; parameter `GenRe`: 0; source-grep `\b(?:GenRe|gen_re)\b`: 0; docs-mention `\b(?:GenRe|gen\ re|gen_re)\b`: 0 | yes |
| Hide the default completion command | absent | undetermined | public-name `CompletionOptions`: 0; parameter `CompletionOptions`: 0; source-grep `\b(?:CompletionOptions|completion_op`: 0; docs-mention `\b(?:CompletionOptions|completion\ o`: 0 | yes |
| Negatable boolean options | absent | undetermined | public-name `negatable_boolean`: 0; parameter `negatable_boolean`: 0; source-grep `\b(?:negatable_boolean)\b`: 0; docs-mention `\b(?:negatable\ boolean|negatable_bo`: 0 | yes |
| Non-greedy optional parameter parsing | absent | undetermined | public-name `non_greedy`: 0; parameter `non_greedy`: 0; source-grep `\b(?:non_greedy)\b`: 0; docs-mention `\b(?:non\ greedy|non_greedy)\b`: 0 | yes |
| parse human readable durations | absent | undetermined | public-name `parse_human`: 0; parameter `parse_human`: 0; source-grep `\b(?:parse_human)\b`: 0; docs-mention `\b(?:parse\ human|parse_human)\b`: 0 |  |
| parse key-value pairs | absent | undetermined | public-name `parse_key`: 0; parameter `parse_key`: 0; source-grep `\b(?:parse_key)\b`: 0; docs-mention `\b(?:parse\ key|parse_key)\b`: 0 |  |
| Prevent greedy argument consumption | absent | undetermined | public-name `prevent_greedy`: 0; parameter `prevent_greedy`: 0; source-grep `\b(?:prevent_greedy)\b`: 0; docs-mention `\b(?:prevent\ greedy|prevent_greedy)`: 0 |  |
| Prevent mutually exclusive flag usage | absent | undetermined | public-name `MarkFlagsMutuallyExclusive`: 0; parameter `MarkFlagsMutuallyExclusive`: 0; source-grep `\b(?:MarkFlagsMutuallyExclusive|mark`: 0; docs-mention `\b(?:MarkFlagsMutuallyExclusive|mark`: 0 | yes |
| Register custom action types | absent | undetermined | public-name `register`: 0; parameter `register`: 0; source-grep `\b(?:register)\b`: 2; docs-mention `\b(?:register)\b`: 6 | yes |
| Require multiple flags together | absent | undetermined | public-name `MarkFlagsRequiredTogether`: 0; parameter `MarkFlagsRequiredTogether`: 0; source-grep `\b(?:MarkFlagsRequiredTogether|mark_`: 0; docs-mention `\b(?:MarkFlagsRequiredTogether|mark\`: 0 | yes |
| Restricting to a single subparser argument | absent | undetermined | public-name `ArgumentParser`: 0; parameter `ArgumentParser`: 0; source-grep `\b(?:ArgumentParser|argument_parser)`: 0; docs-mention `\b(?:ArgumentParser|argument\ parser`: 0 | yes |
| Store attributes in a simple object | absent | undetermined | public-name `store_attributes`: 0; parameter `store_attributes`: 0; source-grep `\b(?:store_attributes)\b`: 0; docs-mention `\b(?:store\ attributes|store_attribu`: 0 |  |
| Suppression of argument values | absent | undetermined | public-name `suppression_argument`: 0; parameter `suppression_argument`: 0; source-grep `\b(?:suppression_argument)\b`: 0; docs-mention `\b(?:suppression\ argument|suppressi`: 0 |  |
| Validate argument type callability | absent | undetermined | public-name `add_argument`: 0; parameter `add_argument`: 0; source-grep `\b(?:add_argument)\b`: 2; docs-mention `\b(?:add\ argument|add_argument)\b`: 0 | yes |
| validate ip address syntax | absent | undetermined | public-name `validate_address`: 0; parameter `validate_address`: 0; source-grep `\b(?:validate_address)\b`: 0; docs-mention `\b(?:validate\ address|validate_addr`: 0 |  |
| validate key-value format | absent | undetermined | public-name `found`: 0; parameter `found`: 0; source-grep `\b(?:found)\b`: 4; docs-mention `\b(?:found)\b`: 2 | yes |

## zod v4.6.7 (`b500a2ee`), its latest release tag

| Capability | Model | Final | Evidence or checks | Disagreement |
|---|---|---|---|---|
| build JSON values with natural syntax | absent | absent | public-name `serde_json`: 0; parameter `serde_json`: 0; source-grep `\b(?:serde_json)\b`: 0; docs-mention `\b(?:serde\ json|serde_json)\b`: 0 |  |
| Check for JSON parsing errors | full | absent | public-name `HasParseError`: 0; parameter `HasParseError`: 0; source-grep `\b(?:HasParseError|has_parse_error)\`: 0; docs-mention `\b(?:HasParseError|has\ parse\ error`: 0 | yes |
| Configure parsing behavior with flags | absent | absent | public-name `kParseTrailingCommasFlag`: 0; parameter `kParseTrailingCommasFlag`: 0; source-grep `\b(?:kParseTrailingCommasFlag|k_pars`: 0; docs-mention `\b(?:k\ parse\ trailing\ commas\ fla`: 0 |  |
| Control library linkage type | absent | absent | public-name `jsoncpp_lib`: 0; parameter `jsoncpp_lib`: 0; source-grep `\b(?:jsoncpp_lib)\b`: 0; docs-mention `\b(?:jsoncpp\ lib|jsoncpp_lib)\b`: 0 |  |
| Detecting JSON parsing errors | full | absent | public-name `HasParseError`: 0; parameter `HasParseError`: 0; source-grep `\b(?:HasParseError|has_parse_error)\`: 0; docs-mention `\b(?:HasParseError|has\ parse\ error`: 0 | yes |
| Generate amalgamated source and header files | absent | absent | public-name `JsonCpp`: 0; parameter `JsonCpp`: 0; source-grep `\b(?:JsonCpp|json_cpp)\b`: 0; docs-mention `\b(?:JsonCpp|json\ cpp|json_cpp)\b`: 0 |  |
| interpolate variables into JSON values | absent | absent | public-name `full_name`: 0; parameter `full_name`: 0; source-grep `\b(?:full_name)\b`: 0; docs-mention `\b(?:full\ name|full_name)\b`: 0 |  |
| Support for arbitrary Java objects | absent | absent | public-name `ThirdPartyClass`: 0; parameter `ThirdPartyClass`: 0; source-grep `\b(?:ThirdPartyClass|third_party_cla`: 0; docs-mention `\b(?:ThirdPartyClass|third\ party\ c`: 0 |  |
| Toggle compilation of test executables | absent | absent | public-name `jsoncpp_check`: 0; parameter `jsoncpp_check`: 0; source-grep `\b(?:jsoncpp_check)\b`: 0; docs-mention `\b(?:jsoncpp\ check|jsoncpp_check)\b`: 0 |  |
| Validate binary format byte integrity | absent | absent | public-name `binary_formats`: 0; parameter `binary_formats`: 0; source-grep `\b(?:binary_formats)\b`: 0; docs-mention `\b(?:binary\ formats|binary_formats)`: 0 |  |
| Return error type for validation results | full | absent | public-name `validStruct`: 0; parameter `validStruct`: 0; source-grep `\b(?:validStruct|valid_struct)\b`: 0; docs-mention `\b(?:valid\ struct|validStruct|valid`: 0 | yes |
| use aliases for function parameters | absent | absent | public-name `how_many`: 0; parameter `how_many`: 0; source-grep `\b(?:how_many)\b`: 0; docs-mention `\b(?:how\ many|how_many)\b`: 0 |  |
| Enforce type consistency for default values | full | full | `packages/zod/src/v3/types.ts::ZodType.default` |  |
| generic data deserialization | full | full | `packages/zod/src/v3/types.ts::ZodType.parse`, `packages/zod/src/v3/types.ts::ZodType.parseAsync`, `packages/zod/src/v3/types.ts::ZodType.safeParse` |  |
| Obtain human-readable error messages | full | full | `packages/zod/src/v3/standard-schema.ts::Issue.message` |  |
| Retrieve value with fallback for missing keys | full | full | `packages/zod/src/v4/core/zsf.ts::$ZSF.default` |  |
| Type inference from default value | full | full | `packages/zod/src/v4/core/schemas.ts::$ZodDefaultDef.defaultValue` |  |
| validate json layout against type | full | full | `packages/zod/src/v4/core/json-schema-generator.ts::JSONSchemaGenerator.emit` |  |
| Allow undefined inputs | full | full | `packages/zod/src/v3/types.ts::ZodUndefined._parse` |  |
| Asynchronously validate and parse input values | full | full | `packages/zod/src/v4/core/parse.ts::validateAsync` |  |
| Conditional error messages based on issue type | full | full | `packages/zod/src/v3/types.ts::ZodTypeDef.errorMap`, `packages/zod/src/v4/classic/compat.ts::ZodIssueCode` |  |
| Customizing default type coercion | full | full | `packages/zod/src/v3/types.ts::ZodType.transform` |  |
| default JSON schema input type | full | full | `packages/zod/src/v4/core/standard-schema.ts::Converter.input`, `packages/zod/src/v4/core/to-json-schema.ts::JSONSchemaGeneratorParams.io` |  |
| Default value substitution | full | full | `packages/zod/src/v4/core/schemas.ts::$ZodDefaultDef.defaultValue`, `packages/zod/src/v4/core/schemas.ts::$ZodPrefaultDef.defaultValue` |  |
| Exact optional properties | full | full | `packages/zod/src/v4/classic/schemas.ts::ZodExactOptional`, `packages/zod/src/v4/classic/schemas.ts::exactOptional` |  |
| nullable optional field with null default | full | full | `packages/zod/src/v4/core/schemas.ts::$ZodDefaultDef.defaultValue` |  |
| optional field with default value | full | full | `packages/zod/src/v4/core/schemas.ts::$ZodDefaultDef.defaultValue`, `packages/zod/src/v4/core/schemas.ts::$ZodPrefaultDef.defaultValue` |  |
| Optional value propagation | full | full | `packages/zod/src/v4/classic/schemas.ts::optional` |  |
| Support URI-safe base64 format | full | full | `packages/zod/src/v4/core/api.ts::$ZodBase64URLParams`, `packages/zod/src/v4/core/schemas.ts::base64urlCharset`, `packages/zod/src/v4/classic/schemas.ts::ZodString.base64url` |  |
| Union optionality propagation | full | full | `packages/zod/src/v4/core/schemas.ts::$ZodUnionInternals.optin` |  |
| Validate base64 string format | full | full | `packages/zod/src/v4/classic/schemas.ts::ZodString.base64`, `packages/zod/src/v4/core/regexes.ts::base64` |  |
| Validate complex data structures | full | full | `packages/zod/src/v3/standard-schema.ts::Props.validate`, `packages/zod/src/v4/core/parse.ts::validate`, `packages/zod/src/v4/core/parse.ts::validateAsync` |  |
| validate integer types | full | full | `packages/zod/src/v3/helpers/util.ts::isInteger` |  |
| convert JSON values to strings | absent | partial | `packages/zod/src/v3/helpers/errorUtil.ts::toString` | yes |
| serialize data structure to writer | absent | partial | `packages/zod/src/v4/core/doc.ts::Doc.write` | yes |
| Bypassing transformations in strict mode | absent | partial | `packages/zod/src/v3/types.ts::ZodString.toUpperCase`, `packages/zod/src/v3/types.ts::ZodType.transform`, `packages/zod/src/v4/classic/schemas.ts::transform` | yes |
| Combine two schemas into one | absent | partial | `packages/zod/src/v3/types.ts::ZodType.nullable`, `packages/zod/src/v3/types.ts::ZodType.optional`, `packages/zod/src/v4/classic/schemas.ts::nullable` | yes |
| Conditional transformation based on original input | absent | partial | `packages/zod/src/v3/types.ts::ZodType.transform`, `packages/zod/src/v4/classic/schemas.ts::transform`, `packages/zod/src/v4/core/api.ts::_transform` | yes |
| custom input type for JSON schema | partial | partial | `packages/zod/src/v4/core/to-json-schema.ts::JSONSchemaGeneratorParams.io`, `packages/zod/src/v4/core/to-json-schema.ts::JSONSchemaGeneratorParams.override` |  |
| Data casting to specific types | absent | partial | `packages/zod/src/v3/ZodError.ts::ZodError.format`, `packages/zod/src/v4/classic/errors.ts::ZodError.format`, `packages/zod/src/v4/classic/schemas.ts::_ZodBigInt.format` | yes |
| Early error termination control | absent | partial | `packages/zod/src/v4/core/schemas.ts::ParseContextInternal.abortEarly` | yes |
| Enforce base64 padding requirement | absent | partial | `packages/zod/src/v3/standard-schema.ts::Props.validate`, `packages/zod/src/v3/types.ts::ZodString.base64`, `packages/zod/src/v4/classic/schemas.ts::ZodString.base64` | yes |
| Extend existing schema types with custom logic | absent | partial | `packages/zod/src/v3/ZodError.ts::ZodError.format`, `packages/zod/src/v3/types.ts::ZodString.date`, `packages/zod/src/v4/classic/coerce.ts::date` | yes |
| extend type validation logic | absent | partial | `packages/zod/src/v3/types.ts::ZodBigInt._addCheck`, `packages/zod/src/v3/types.ts::ZodDate._addCheck`, `packages/zod/src/v3/types.ts::ZodNumber._addCheck` | yes |
| Immutability through schema cloning | partial | partial | `packages/zod/src/v4/core/schemas.ts::_$ZodTypeInternals.parent` |  |
| invalid schema detection | absent | partial | `packages/zod/src/v3/types.ts::ZodArrayDef.maxLength`, `packages/zod/src/v3/types.ts::ZodString.max`, `packages/zod/src/v3/types.ts::ZodString.maxLength` | yes |
| Mark schema as readonly | absent | partial | `packages/zod/src/v3/types.ts::ZodType.readonly`, `packages/zod/src/v4/classic/schemas.ts::readonly`, `packages/zod/src/v4/core/api.ts::_readonly` | yes |
| Mutate schema prototypes for global extension | absent | partial | `packages/tsc/generate.ts::GenerateExtendChainParams.custom`, `packages/tsc/generate.ts::GenerateObjectsParams.custom`, `packages/zod/src/v3/types.ts::custom` | yes |
| Perform partial or filtered struct validation | partial | partial | `packages/zod/src/v4/classic/deep-partial.ts::deepPartial` |  |
| Removal of unknown object keys | absent | partial | `packages/zod/src/v3/helpers/util.ts::objectKeys` | yes |
| Required value enforcement | full | partial | `packages/zod/src/v3/types.ts::ZodType.optional`, `packages/zod/src/v4/classic/schemas.ts::optional`, `packages/zod/src/v4/core/api.ts::_optional` | yes |
| restrict json schema input type mode | absent | partial | `packages/zod/src/v4/core/json-schema.ts::JSONSchema`, `packages/zod/src/v4/core/json-schema.ts::_JSONSchema`, `packages/zod/src/v4/core/standard-schema.ts::Props.jsonSchema` | yes |
| Restrict string to alphanumeric characters | absent | partial | `packages/zod/src/v3/standard-schema.ts::Props.validate`, `packages/zod/src/v4/core/parse.ts::validate`, `packages/zod/src/v4/core/standard-schema.ts::Props.validate` | yes |
| Sequential value transformation during casting | absent | partial | `packages/zod/src/v3/types.ts::ZodString.toUpperCase`, `packages/zod/src/v3/types.ts::ZodType.transform`, `packages/zod/src/v4/classic/schemas.ts::transform` | yes |
| Thread-safe singleton validation entry point | absent | partial | `packages/zod/src/v3/standard-schema.ts::Props.validate`, `packages/zod/src/v4/core/parse.ts::validate`, `packages/zod/src/v4/core/standard-schema.ts::Props.validate` | yes |
| Transform input values during validation | absent | partial | `packages/zod/src/v3/types.ts::ZodType.transform`, `packages/zod/src/v4/classic/schemas.ts::transform`, `packages/zod/src/v4/core/api.ts::_transform` | yes |
| validate data type | absent | partial | `packages/zod/src/v3/standard-schema.ts::Props.validate`, `packages/zod/src/v4/core/parse.ts::CompiledBag.validator`, `packages/zod/src/v4/core/parse.ts::validate` | yes |
| validate object types | absent | partial | `packages/zod/src/v3/types.ts::ZodBigIntDef.checks`, `packages/zod/src/v3/types.ts::ZodDateDef.checks`, `packages/zod/src/v3/types.ts::ZodNumberDef.checks` | yes |
| Aborting parsing on error or schema mismatch | absent | undetermined | public-name `Reader`: 0; parameter `Reader`: 0; source-grep `\b(?:Reader|reader)\b`: 0; docs-mention `\b(?:Reader|reader)\b`: 1 | yes |
| Aborting parsing on handler error | absent | undetermined | public-name `Reader`: 0; parameter `Reader`: 0; source-grep `\b(?:Reader|reader)\b`: 0; docs-mention `\b(?:Reader|reader)\b`: 1 | yes |
| Binary compatibility across major versions | absent | undetermined | public-name `binary_compatibility`: 0; parameter `binary_compatibility`: 0; source-grep `\b(?:binary_compatibility)\b`: 0; docs-mention `\b(?:binary\ compatibility|binary_co`: 0 | yes |
| Direct access to internal JSON pointer | absent | undetermined | public-name `get_ptr`: 0; parameter `get_ptr`: 0; source-grep `\b(?:get_ptr)\b`: 0; docs-mention `\b(?:get\ ptr|get_ptr)\b`: 0 | yes |
| Enforce strict ISO compliance | absent | undetermined | public-name `enforce_strict`: 0; parameter `enforce_strict`: 0; source-grep `\b(?:enforce_strict)\b`: 0; docs-mention `\b(?:enforce\ strict|enforce_strict)`: 0 |  |
| generic data serialization | absent | undetermined | public-name `generic_data`: 0; parameter `generic_data`: 0; source-grep `\b(?:generic_data)\b`: 0; docs-mention `\b(?:generic\ data|generic_data)\b`: 0 |  |
| Handle invalid index access | absent | undetermined | public-name `handle_invalid`: 0; parameter `handle_invalid`: 0; source-grep `\b(?:handle_invalid)\b`: 0; docs-mention `\b(?:handle\ invalid|handle_invalid)`: 0 |  |
| Handle untyped JSON representations | absent | undetermined | public-name `handle_untyped`: 0; parameter `handle_untyped`: 0; source-grep `\b(?:handle_untyped)\b`: 0; docs-mention `\b(?:handle\ untyped|handle_untyped)`: 0 |  |
| Handling of different JSON value types | absent | undetermined | public-name `Reader`: 0; parameter `Reader`: 0; source-grep `\b(?:Reader|reader)\b`: 0; docs-mention `\b(?:Reader|reader)\b`: 1 | yes |
| Identify specific parsing error types | absent | undetermined | public-name `identify_specific`: 0; parameter `identify_specific`: 0; source-grep `\b(?:identify_specific)\b`: 0; docs-mention `\b(?:identify\ specific|identify_spe`: 0 | yes |
| Identifying the error location | absent | undetermined | public-name `identifying_error`: 0; parameter `identifying_error`: 0; source-grep `\b(?:identifying_error)\b`: 0; docs-mention `\b(?:identifying\ error|identifying_`: 0 |  |
| Index untyped JSON values | absent | undetermined | public-name `index_untyped`: 0; parameter `index_untyped`: 0; source-grep `\b(?:index_untyped)\b`: 0; docs-mention `\b(?:index\ untyped|index_untyped)\b`: 0 |  |
| Iterating through JSON object members | absent | undetermined | public-name `iterating_through`: 0; parameter `iterating_through`: 0; source-grep `\b(?:iterating_through)\b`: 0; docs-mention `\b(?:iterating\ through|iterating_th`: 0 |  |
| Mapping JSON types to C++ types | absent | undetermined | public-name `Reader`: 0; parameter `Reader`: 0; source-grep `\b(?:Reader|reader)\b`: 0; docs-mention `\b(?:Reader|reader)\b`: 1 | yes |
| Parse JSON from multiple sources | absent | undetermined | public-name `serde_json`: 0; parameter `serde_json`: 0; source-grep `\b(?:serde_json)\b`: 0; docs-mention `\b(?:serde\ json|serde_json)\b`: 0 | yes |
| Print untyped values as JSON | absent | undetermined | public-name `print_untyped`: 0; parameter `print_untyped`: 0; source-grep `\b(?:print_untyped)\b`: 0; docs-mention `\b(?:print\ untyped|print_untyped)\b`: 0 |  |
| Processing of JSON strings with null characters | absent | undetermined | public-name `strlen`: 0; parameter `strlen`: 0; source-grep `\b(?:strlen)\b`: 0; docs-mention `\b(?:strlen)\b`: 0 | yes |
| Require object type for key-based access | absent | undetermined | public-name `type_error`: 0; parameter `type_error`: 0; source-grep `\b(?:type_error)\b`: 0; docs-mention `\b(?:type\ error|type_error)\b`: 1 | yes |
| Restricted usage of value retrieval on non-objects | absent | undetermined | public-name `basic_json`: 0; parameter `basic_json`: 0; source-grep `\b(?:basic_json)\b`: 0; docs-mention `\b(?:basic\ json|basic_json)\b`: 0 | yes |
| Retrieve the error character offset | absent | undetermined | public-name `retrieve_error`: 0; parameter `retrieve_error`: 0; source-grep `\b(?:retrieve_error)\b`: 0; docs-mention `\b(?:retrieve\ error|retrieve_error)`: 0 |  |
| Retrieve value with fallback for JSON pointers | absent | undetermined | public-name `retrieve_fallback`: 0; parameter `retrieve_fallback`: 0; source-grep `\b(?:retrieve_fallback)\b`: 0; docs-mention `\b(?:retrieve\ fallback|retrieve_fal`: 0 |  |
| Retrieve value with fallback for missing keys 1669 | absent | undetermined | public-name `retrieve_fallback`: 0; parameter `retrieve_fallback`: 0; source-grep `\b(?:retrieve_fallback)\b`: 0; docs-mention `\b(?:retrieve\ fallback|retrieve_fal`: 0 | yes |
| serialize structure to json string | absent | undetermined | public-name `serialize_structure`: 0; parameter `serialize_structure`: 0; source-grep `\b(?:serialize_structure)\b`: 0; docs-mention `\b(?:serialize\ structure|serialize_`: 0 | yes |
| Structural traversal of objects and arrays | absent | undetermined | public-name `Reader`: 0; parameter `Reader`: 0; source-grep `\b(?:Reader|reader)\b`: 0; docs-mention `\b(?:Reader|reader)\b`: 1 | yes |
| Treat warnings as compilation errors | absent | undetermined | public-name `treat_warnings`: 0; parameter `treat_warnings`: 0; source-grep `\b(?:treat_warnings)\b`: 0; docs-mention `\b(?:treat\ warnings|treat_warnings)`: 0 |  |
| Annotate errors with visual pointers | absent | undetermined | public-name `annotate`: 0; parameter `annotate`: 0; source-grep `\b(?:annotate)\b`: 0; docs-mention `\b(?:annotate)\b`: 1 | yes |
| Check for character presence in field | absent | undetermined | public-name `check_character`: 0; parameter `check_character`: 0; source-grep `\b(?:check_character)\b`: 0; docs-mention `\b(?:check\ character|check_characte`: 0 |  |
| Compare field against another field | absent | undetermined | public-name `compare_field`: 0; parameter `compare_field`: 0; source-grep `\b(?:compare_field)\b`: 0; docs-mention `\b(?:compare\ field|compare_field)\b`: 0 |  |
| Configurable validation behavior options | absent | undetermined | public-name `WithRequiredStructEnabled`: 0; parameter `WithRequiredStructEnabled`: 0; source-grep `\b(?:WithRequiredStructEnabled|with_`: 0; docs-mention `\b(?:WithRequiredStructEnabled|with\`: 0 | yes |
| Custom type value extraction | absent | undetermined | public-name `NullString`: 0; parameter `NullString`: 0; source-grep `\b(?:NullString|null_string)\b`: 0; docs-mention `\b(?:NullString|null\ string|null_st`: 0 | yes |
| default property non-modification | absent | undetermined | public-name `default_property`: 0; parameter `default_property`: 0; source-grep `\b(?:default_property)\b`: 0; docs-mention `\b(?:default\ property|default_prope`: 0 |  |
| Distinguish between input errors and validation failures | absent | undetermined | public-name `badInput`: 0; parameter `badInput`: 0; source-grep `\b(?:badInput|bad_input)\b`: 0; docs-mention `\b(?:bad\ input|badInput|bad_input)\`: 1 | yes |
| Distinguish between validation failures and misuse | absent | undetermined | public-name `nonStructValue`: 0; parameter `nonStructValue`: 0; source-grep `\b(?:nonStructValue|non_struct_value`: 0; docs-mention `\b(?:non\ struct\ value|nonStructVal`: 0 | yes |
| Enable required struct validation behavior | absent | undetermined | public-name `WithRequiredStructEnabled`: 0; parameter `WithRequiredStructEnabled`: 0; source-grep `\b(?:WithRequiredStructEnabled|with_`: 0; docs-mention `\b(?:WithRequiredStructEnabled|with\`: 0 | yes |
| Perform relative field comparisons | absent | undetermined | public-name `perform_relative`: 0; parameter `perform_relative`: 0; source-grep `\b(?:perform_relative)\b`: 0; docs-mention `\b(?:perform\ relative|perform_relat`: 0 |  |
| Perform validation on entire data structures | absent | undetermined | public-name `StructLevel`: 0; parameter `StructLevel`: 0; source-grep `\b(?:StructLevel|struct_level)\b`: 0; docs-mention `\b(?:StructLevel|struct\ level|struc`: 0 | yes |
| prevent validator on instance method | absent | undetermined | public-name `BaseModel`: 0; parameter `BaseModel`: 0; source-grep `\b(?:BaseModel|base_model)\b`: 0; docs-mention `\b(?:BaseModel|base\ model|base_mode`: 0 | yes |
| Track field locations in error paths | absent | undetermined | public-name `actualNs`: 0; parameter `actualNs`: 0; source-grep `\b(?:actualNs|actual_ns)\b`: 0; docs-mention `\b(?:actual\ ns|actualNs|actual_ns)\`: 0 | yes |
| validate numeric types | absent | undetermined | public-name `numbers`: 0; parameter `numbers`: 0; source-grep `\b(?:numbers)\b`: 3; docs-mention `\b(?:numbers)\b`: 9 | yes |

## entity-framework-core (`3f1e6b1e`), the blind repository

| Capability | Model | Final | Evidence or checks | Disagreement |
|---|---|---|---|---|
| Automating database schema synchronization | partial | absent | public-name `AutoMigrate`: 0; parameter `AutoMigrate`: 0; source-grep `\b(?:AutoMigrate|auto_migrate)\b`: 0; docs-mention `\b(?:AutoMigrate|auto\ migrate|auto_`: 0 | yes |
| Custom mutability for attribute converters | absent | absent | public-name `MyPlan`: 0; parameter `MyPlan`: 0; source-grep `\b(?:MyPlan|my_plan)\b`: 0; docs-mention `\b(?:MyPlan|my\ plan|my_plan)\b`: 0 |  |
| Managing relationships between different data models | partial | absent | public-name `gorm`: 0; parameter `gorm`: 0; source-grep `\b(?:gorm)\b`: 0; docs-mention `\b(?:gorm)\b`: 0 | yes |
| Mapping basic Java types to database | absent | absent | public-name `LocalDate`: 0; parameter `LocalDate`: 0; source-grep `\b(?:LocalDate|local_date)\b`: 0; docs-mention `\b(?:LocalDate|local\ date|local_dat`: 0 |  |
| sqlite date time storage format | absent | absent | public-name `storage_format`: 0; parameter `storage_format`: 0; source-grep `\b(?:storage_format)\b`: 0; docs-mention `\b(?:storage\ format|storage_format)`: 0 |  |
| Enable change-tracking via dynamic proxies | full | full | `src/EFCore.Proxies/ProxiesExtensions.cs::UseChangeTrackingProxies` |  |
| Enable lazy-loading via dynamic proxies | full | full | `src/EFCore.Proxies/ProxiesExtensions.cs::UseLazyLoadingProxies` |  |
| Managing atomic database operations and rollbacks | full | full | `src/EFCore.Relational/Storage/RelationalConnection.cs::RollbackTransaction`, `src/EFCore/Infrastructure/DatabaseFacade.cs::CommitTransaction` |  |
| Mapping persistent attributes to vector types | full | full | `src/EFCore.SqlServer/Storage/Internal/SqlServerVectorTypeMapping.cs::SqlServerVectorTypeMapping`, `src/EFCore.Cosmos/Storage/Internal/CosmosVectorTypeMapping.cs::CosmosVectorTypeMapping`, `src/EFCore.Cosmos/Metadata/Internal/CosmosVectorType.cs::CosmosVectorType` |  |
| Object-relational mapping for database interaction | full | full | `src/EFCore.Relational/Storage/RelationalTypeMapping.cs::RelationalTypeMapping`, `src/EFCore.Relational/Storage/RelationalTypeMappingSource.cs::RelationalTypeMappingSource`, `src/EFCore/Metadata/RuntimeModel.cs::AddTypeMappingConfiguration` |  |
| Specification of migration assembly location | full | full | `src/EFCore.Relational/Infrastructure/RelationalOptionsExtension.cs::WithMigrationsAssembly` |  |
| Automatic migration assembly selection | absent | partial | `src/EFCore.SqlServer/Extensions/SqlServerDbContextOptionsBuilderExtensions.cs::UseSqlServer` | yes |
| Convert Java types to other representations | absent | partial | `src/EFCore.Cosmos/Query/Internal/CosmosSqlTranslatingExpressionVisitor.cs::Convert`, `src/EFCore.Cosmos/Query/Internal/SqlExpressionFactory.cs::Convert`, `src/EFCore.InMemory/Query/Internal/InMemoryExpressionTranslatingExpressionVisitor.cs::Convert` | yes |
| Force column quoting | absent | partial | `src/EFCore.Design/Extensions/Internal/DatabaseColumnExtensions.cs::DisplayName`, `src/EFCore.Design/Extensions/Internal/DatabaseColumnExtensions.cs::IsKeyOrIndex`, `src/EFCore.Design/Extensions/Internal/DatabaseColumnExtensions.cs::IsRowVersion` | yes |
| Read and write Java types to JDBC | absent | partial | `src/EFCore.Design/Design/Internal/OperationReporterExtensions.cs::Write`, `src/EFCore.Design/Scaffolding/Internal/CSharpDbContextGenerator.cs::Write`, `src/EFCore.Design/Scaffolding/Internal/CSharpEntityTypeGenerator.cs::Write` | yes |
| SQLite date bind parameter restriction | absent | partial | `src/EFCore.Sqlite.Core/Query/Internal/SqliteSqlExpressionFactory.cs::Date` | yes |
| User data value parameterization | absent | partial | `src/EFCore/Storage/Json/Utf8JsonReaderManager.cs::Skip` | yes |
| Caching type mappings for query parameters | absent | undetermined | public-name `caching_type`: 0; parameter `caching_type`: 0; source-grep `\b(?:caching_type)\b`: 0; docs-mention `\b(?:caching\ type|caching_type)\b`: 0 | yes |
| Client constructor configuration | absent | undetermined | public-name `PrismaClient`: 0; parameter `PrismaClient`: 0; source-grep `\b(?:PrismaClient|prisma_client)\b`: 0; docs-mention `\b(?:PrismaClient|prisma\ client|pri`: 0 | yes |
| Compile all project source files | absent | undetermined | public-name `compile_all`: 0; parameter `compile_all`: 0; source-grep `\b(?:compile_all)\b`: 0; docs-mention `\b(?:compile\ all|compile_all)\b`: 0 |  |
| Configure environment for IDE compatibility | absent | undetermined | public-name `EFCore`: 0; parameter `EFCore`: 0; source-grep `\b(?:EFCore|efcore)\b`: 1219; docs-mention `\b(?:EFCore|efcore)\b`: 24 | yes |
| Determine if an attribute is modified | absent | undetermined | public-name `determine_attribute`: 0; parameter `determine_attribute`: 0; source-grep `\b(?:determine_attribute)\b`: 0; docs-mention `\b(?:determine\ attribute|determine_`: 0 |  |
| Execute the project test suite | absent | undetermined | public-name `execute_project`: 0; parameter `execute_project`: 0; source-grep `\b(?:execute_project)\b`: 0; docs-mention `\b(?:execute\ project|execute_projec`: 0 |  |
| explicit numeric type precision | absent | undetermined | public-name `explicit_numeric`: 0; parameter `explicit_numeric`: 0; source-grep `\b(?:explicit_numeric)\b`: 0; docs-mention `\b(?:explicit\ numeric|explicit_nume`: 0 |  |
| Restore project dependencies and packages | absent | undetermined | public-name `restore_project`: 0; parameter `restore_project`: 0; source-grep `\b(?:restore_project)\b`: 0; docs-mention `\b(?:restore\ project|restore_projec`: 0 |  |
| sqlite date time value matching | absent | undetermined | public-name `time_matching`: 0; parameter `time_matching`: 0; source-grep `\b(?:time_matching)\b`: 0; docs-mention `\b(?:time\ matching|time_matching)\b`: 0 |  |
| SQLite microsecond formatting | absent | undetermined | public-name `Time`: 0; parameter `Time`: 0; source-grep `\b(?:Time|time)\b`: 169; docs-mention `\b(?:Time|time)\b`: 7 | yes |
| subquery eager loading | absent | undetermined | public-name `subquery_eager`: 0; parameter `subquery_eager`: 0; source-grep `\b(?:subquery_eager)\b`: 0; docs-mention `\b(?:subquery\ eager|subquery_eager)`: 0 |  |
| Support for sparse vector data types | absent | undetermined | public-name `JdbcTypeCode`: 0; parameter `JdbcTypeCode`: 0; source-grep `\b(?:JdbcTypeCode|jdbc_type_code)\b`: 0; docs-mention `\b(?:JdbcTypeCode|jdbc\ type\ code|j`: 0 | yes |

## Spot check of click's final `absent` statuses (this session's judgment, disclosed)

| Capability | Model said | Reading |
|---|---|---|
| Combine multiple argument validation rules | absent  | plausibly absent (no combinator for positional-count validators) |
| Customize documentation output via callbacks | absent  | absent (no documentation generator) |
| Customize rendered command links | absent  | absent (no documentation generator) |
| Default file completion for arguments | partial src/click/types.py::File.shell_complete | wrong: partial (`File.shell_complete`, as the model said) |
| Disable all completion descriptions | absent  | plausibly absent |
| Enabling suggestions for mistyped inputs | full src/click/types.py::Choice.convert | wrong: click suggests close names (`NoSuchOption`), as the model said |
| Enforce mandatory individual flags | full src/click/core.py::Parameter | wrong: `required=True`, as the model said |
| Flag value file completion with extensions | absent  | plausibly absent (no extension filter) |
| Prepend content to rendered files | absent  | absent (no documentation generator) |
| Reporting errors during argument creation or usage | full src/click/exceptions.py::BadArgumentUsage | wrong: `BadParameter`, `UsageError`, as the model said |
| restrict values to custom enums | full src/click/types.py::Choice | wrong: `click.Choice`, as the model said |
| support foreign enum values | absent  | plausibly absent (no enum-class adapter) |

**5 of the absences are wrong, and in each the model was right:** it cited click's real symbol, and the rule that the mechanical result wins overrode it. The mechanical check searched a peer's name (`MarkFlagRequired`, `ValidArgs`, `ArgumentError`) that click spells differently. These are the disagreements the rule makes; they are counted and shown, not hidden.
