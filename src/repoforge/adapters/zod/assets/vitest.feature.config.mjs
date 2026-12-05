// RepoForge, adapter 'zod': runs only the task's feature tests, against the library's sources, without type checking
// (the tests call an API that does not exist before the feature is added). zod's own suite runs with zod's own config.
import { defineConfig } from "vitest/config";

const conditions = ["@zod/source", "default"];

export default defineConfig({
  resolve: { conditions, externalConditions: conditions },
  ssr: { resolve: { conditions, externalConditions: conditions } },
  test: {
    include: ["packages/zod/src/repoforge-feature/**/*.test.ts"],
    watch: false,
    isolate: true,
    typecheck: { enabled: false },
  },
});
