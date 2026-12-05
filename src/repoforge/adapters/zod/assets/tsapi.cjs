// RepoForge, adapter 'zod': two questions answered with the TypeScript compiler API, inside the pinned image.
//   node tsapi.cjs study <repo>          -> the classic API's exports and the members of its schema interfaces
//   node tsapi.cjs sites <request.json>  -> for each changed line, the innermost named declaration around it
const path = require("path");
const fs = require("fs");

function load(repo) {
  return require(require.resolve("typescript", { paths: [repo] }));
}

function study(repo) {
  const ts = load(repo);
  const entry = path.join(repo, "packages/zod/src/v4/classic/external.ts");
  const program = ts.createProgram([entry], {
    target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.NodeNext, moduleResolution: ts.ModuleResolutionKind.NodeNext,
    strict: true, noEmit: true, skipLibCheck: true, customConditions: ["@zod/source"], types: [],
  });
  const checker = program.getTypeChecker();
  const source = program.getSourceFile(entry);
  const exported = checker.getExportsOfModule(checker.getSymbolAtLocation(source));
  const names = exported.map((s) => s.getName()).sort();
  const members = {};
  const schemas = program.getSourceFile(path.join(repo, "packages/zod/src/v4/classic/schemas.ts"));
  schemas.forEachChild((node) => {
    if (ts.isInterfaceDeclaration(node) && /^_?Zod/.test(node.name.text)) {
      const type = checker.getTypeAtLocation(node.name);
      members[node.name.text] = checker.getPropertiesOfType(type).map((p) => p.getName()).sort();
    }
  });
  process.stdout.write(JSON.stringify({ typescript: ts.version, exports: names, interfaces: members }, null, 1));
}

function spans(ts, file, text) {
  const sf = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
  const out = [];
  const visit = (node, prefix) => {
    let name;
    if ((ts.isFunctionDeclaration(node) || ts.isClassDeclaration(node) || ts.isInterfaceDeclaration(node) ||
         ts.isTypeAliasDeclaration(node)) && node.name) name = node.name.text;
    else if (ts.isMethodDeclaration(node) || ts.isMethodSignature(node)) name = node.name.getText(sf);
    else if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name) && node.initializer &&
             (ts.isCallExpression(node.initializer) || ts.isArrowFunction(node.initializer) ||
              ts.isFunctionExpression(node.initializer) || ts.isNewExpression(node.initializer))) {
      // a local constant inside a function is part of that function, not a site of its own
      if (node.parent.parent.parent === sf) name = node.name.text;
    }
    let next = prefix;
    if (name) {
      const qualified = prefix ? `${prefix}.${name}` : name;
      const start = sf.getLineAndCharacterOfPosition(node.getStart(sf)).line + 1;
      const end = sf.getLineAndCharacterOfPosition(node.getEnd()).line + 1;
      out.push([start, end, qualified]);
      next = qualified;
    }
    node.forEachChild((child) => visit(child, next));
  };
  visit(sf, "");
  return out;
}

function sites(request) {
  const req = JSON.parse(fs.readFileSync(request, "utf8"));
  const ts = load(req.repo);
  const out = {};
  for (const [file, entry] of Object.entries(req.files)) {
    const result = {};
    for (const side of ["old", "new"]) {
      const list = entry[side] ? spans(ts, file, entry[side]) : [];
      result[side] = {};
      for (const line of entry[`${side}_lines`]) {
        const inside = list.filter(([a, b]) => a <= line && line <= b).sort((x, y) => (x[1] - x[0]) - (y[1] - y[0]));
        result[side][line] = inside.length ? inside[0][2] : "<module>";
      }
    }
    out[file] = result;
  }
  process.stdout.write(JSON.stringify(out));
}

const [, , command, argument] = process.argv;
if (command === "study") study(argument);
else if (command === "sites") sites(argument);
else process.exit(2);
