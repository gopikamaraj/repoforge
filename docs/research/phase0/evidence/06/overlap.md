# Stage 6: anchor overlap of the new tasks (D7 rule: duplicate if functions Jaccard >= 0.5)

Measured with repoforge.packaging.variation.measure over contracts/click/* and contracts/research-ir/*.

| New task | vs | functions Jaccard | files Jaccard | test-API Jaccard |
|---|---|---|---|---|
| click-key-value | click-conflicts-with | 0.00 | 0.00 | 0.36 |
| click-key-value | click-duration | 0.11 | 1.00 | 0.38 |
| click-key-value | click-envvar-error-hint | 0.00 | 0.00 | 0.40 |
| click-key-value | click-invoke-parameter-source | 0.00 | 0.00 | 0.32 |
| click-key-value | click-metavar-ellipsis | 0.00 | 0.00 | 0.40 |
| click-key-value | click-max-uses | 0.00 | 0.00 | 0.69 |
| click-key-value | click-together-with | 0.00 | 0.00 | 0.69 |
| click-max-uses | click-conflicts-with | 0.33 | 1.00 | 0.44 |
| click-max-uses | click-duration | 0.00 | 0.00 | 0.47 |
| click-max-uses | click-envvar-error-hint | 0.00 | 1.00 | 0.50 |
| click-max-uses | click-invoke-parameter-source | 0.00 | 1.00 | 0.32 |
| click-max-uses | click-metavar-ellipsis | 0.00 | 1.00 | 0.50 |
| click-max-uses | click-key-value | 0.00 | 0.00 | 0.69 |
| click-max-uses | click-together-with | 0.40 | 1.00 | 1.00 |
| click-together-with | click-conflicts-with | 0.50 | 1.00 | 0.44 |
| click-together-with | click-duration | 0.00 | 0.00 | 0.47 |
| click-together-with | click-envvar-error-hint | 0.00 | 1.00 | 0.50 |
| click-together-with | click-invoke-parameter-source | 0.00 | 1.00 | 0.32 |
| click-together-with | click-metavar-ellipsis | 0.00 | 1.00 | 0.50 |
| click-together-with | click-key-value | 0.00 | 0.00 | 0.69 |
| click-together-with | click-max-uses | 0.40 | 1.00 | 1.00 |
