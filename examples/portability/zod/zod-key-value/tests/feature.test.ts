// Feature tests for key-value, generated from its IR by RepoForge (adapter zod).
// Only zod's public API is used. Expected outcomes come from the IR interpreter.
import { expect, test } from "vitest";
import * as z from "../v4/classic/index.js";

interface Case {
  name: string;
  input: any;
  ok: boolean;
  expected: any;
  plain: boolean;
  options: any;
  defaults: Record<string, string>;
}

const CASES: Case[] = [
  {"defaults": {}, "expected": [["alpha", "1"]], "input": ["alpha=1"], "name": "def_src cli_only c001", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"]], "input": "beta=two", "name": "def_src env_only c002", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"]], "input": ["gamma=3"], "name": "def_src config_only c003", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["beta", "two"]], "input": "alpha=1,beta=two", "name": "def_split two_items c010", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["beta", "two"]], "input": " alpha=1 , beta=two ", "name": "def_split spaces c011", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["beta", "two"]], "input": "alpha=1,,beta=two", "name": "def_split empty_item c012", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"]], "input": "alpha=1", "name": "def_split one_item c013", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"]], "input": "alpha=1,", "name": "def_split trailing c014", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["name", "value"]], "input": ["name=value"], "name": "def_pair pair c015", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["name", ""]], "input": ["name="], "name": "def_pair empty_value c016", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["name", "a=b"]], "input": ["name=a=b"], "name": "def_pair separator_in_value c017", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["name", "value"]], "input": ["  name=value "], "name": "def_pair padded c018", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'novalue' is not a valid NAME=VALUE pair."], "input": ["novalue"], "name": "def_pair no_separator c019", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'=value' is not a valid NAME=VALUE pair."], "input": ["=value"], "name": "def_pair empty_key c020", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'1name=value' is not a valid NAME=VALUE pair."], "input": ["1name=value"], "name": "def_pair bad_key c021", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'' is not a valid NAME=VALUE pair."], "input": [""], "name": "def_pair empty c022", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["alpha", "1"], ["gamma", "3"]], "input": ["alpha=1", "alpha=1", "gamma=3"], "name": "differential d000", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["alpha", "1"], ["gamma", "3"]], "input": ["beta=two", "alpha=1", "gamma=3"], "name": "differential d001", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["gamma", "3"]], "input": ["gamma=3", "gamma=3"], "name": "differential d002", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["gamma", "3"], ["beta", "two"]], "input": ["beta=two", "gamma=3", "beta=two"], "name": "differential d003", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["alpha", "1"]], "input": "beta=two,alpha=1", "name": "differential d004", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["gamma", "3"], ["gamma", "3"]], "input": ["alpha=1", "gamma=3", "gamma=3"], "name": "differential d009", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["gamma", "3"], ["beta", "two"]], "input": "beta=two,gamma=3,beta=two", "name": "differential d012", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["alpha", "1"], ["beta", "two"]], "input": ["gamma=3", "alpha=1", "beta=two"], "name": "differential d015", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["beta", "two"], ["gamma", "3"]], "input": ["beta=two", "beta=two", "gamma=3"], "name": "differential d016", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"]], "input": ["beta=two"], "name": "differential d017", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["beta", "two"], ["alpha", "1"]], "input": ["gamma=3", "beta=two", "alpha=1"], "name": "differential d018", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["beta", "two"]], "input": "beta=two,beta=two", "name": "differential d019", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["gamma", "3"]], "input": ["beta=two", "gamma=3"], "name": "differential d020", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["alpha", "1"], ["gamma", "3"]], "input": ["gamma=3", "alpha=1", "gamma=3"], "name": "differential d021", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["beta", "two"]], "input": ["beta=two", "beta=two"], "name": "differential d022", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"]], "input": "gamma=3", "name": "differential d023", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["alpha", "1"]], "input": "gamma=3,alpha=1", "name": "differential d024", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["alpha", "1"]], "input": ["beta=two", "alpha=1"], "name": "differential d027", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["beta", "two"]], "input": ["gamma=3", "beta=two"], "name": "differential d028", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["beta", "two"], ["beta", "two"]], "input": ["alpha=1", "beta=two", "beta=two"], "name": "differential d029", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["alpha", "1"]], "input": ["alpha=1", "alpha=1"], "name": "differential d033", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["beta", "two"], ["gamma", "3"]], "input": "alpha=1,beta=two,gamma=3", "name": "differential d036", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["alpha", "1"]], "input": ["gamma=3", "alpha=1"], "name": "differential d037", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["beta", "two"]], "input": ["alpha=1", "beta=two"], "name": "differential d040", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["alpha", "1"], ["alpha", "1"]], "input": "gamma=3,alpha=1,alpha=1", "name": "differential d045", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["beta", "two"], ["alpha", "1"], ["alpha", "1"]], "input": ["beta=two", "alpha=1", "alpha=1"], "name": "differential d051", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["gamma", "3"], ["alpha", "1"]], "input": ["alpha=1", "gamma=3", "alpha=1"], "name": "differential d052", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["gamma", "3"]], "input": ["alpha=1", "gamma=3"], "name": "differential d058", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["beta", "two"], ["gamma", "3"]], "input": ["gamma=3", "beta=two", "gamma=3"], "name": "differential d059", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["beta", "two"]], "input": "gamma=3,beta=two", "name": "differential d064", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["alpha", "1"], ["alpha", "1"], ["beta", "two"]], "input": ["alpha=1", "alpha=1", "beta=two"], "name": "differential d072", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["gamma", "3"], ["gamma", "3"], ["beta", "two"]], "input": ["gamma=3", "gamma=3", "beta=two"], "name": "differential d075", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1"]], "input": "a=1", "name": "boundary b001", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'b = 2' is not a valid NAME=VALUE pair."], "input": " b = 2 ", "name": "boundary b002", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", ""]], "input": "a=", "name": "boundary b003", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'=x' is not a valid NAME=VALUE pair."], "input": "=x", "name": "boundary b004", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'a' is not a valid NAME=VALUE pair."], "input": "a", "name": "boundary b005", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'1a=2' is not a valid NAME=VALUE pair."], "input": "1a=2", "name": "boundary b006", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'a b=1' is not a valid NAME=VALUE pair."], "input": "a b=1", "name": "boundary b007", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "=b"]], "input": "a==b", "name": "boundary b008", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1=2"]], "input": "a=1=2", "name": "boundary b009", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["_x", "1"]], "input": "_x=1", "name": "boundary b010", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["A1", "z"]], "input": "A1=z", "name": "boundary b011", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'a-b=1' is not a valid NAME=VALUE pair."], "input": "a-b=1", "name": "boundary b012", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1"], ["b", "2"]], "input": "a=1,b=2", "name": "boundary b013", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1"], ["b", "2"]], "input": "a=1,,b=2", "name": "boundary b014", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1"], ["b", "2"]], "input": " a=1 , b=2 ,", "name": "boundary b015", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [], "input": ",", "name": "boundary b016", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [], "input": " , ", "name": "boundary b017", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'bad' is not a valid NAME=VALUE pair."], "input": "a=1,bad", "name": "boundary b018", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'bad' is not a valid NAME=VALUE pair."], "input": "bad,a=1", "name": "boundary b019", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "\"it's\" is not a valid NAME=VALUE pair."], "input": "it's", "name": "boundary b020", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'x\\'\"y' is not a valid NAME=VALUE pair."], "input": "x'\"y", "name": "boundary b021", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1"]], "input": "a=1\n", "name": "boundary b022", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'\u00e9=1' is not a valid NAME=VALUE pair."], "input": "\u00e9=1", "name": "boundary b023", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'a\\\\b' is not a valid NAME=VALUE pair."], "input": "a\\b", "name": "boundary b024", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1"], ["b", "2"]], "input": ["a=1", "b=2"], "name": "boundary b025", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["a", "1,b=2"]], "input": ["a=1,b=2"], "name": "boundary b026", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["c", "3"]], "input": [" c=3 "], "name": "boundary b027", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'bad' is not a valid NAME=VALUE pair."], "input": ["a=1", "bad"], "name": "boundary b028", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'bad' is not a valid NAME=VALUE pair."], "input": ["bad", "=x"], "name": "boundary b029", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'no' is not a valid NAME=VALUE pair."], "input": ["ok=1", "no"], "name": "boundary b031", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "'tab\\there' is not a valid NAME=VALUE pair."], "input": ["tab\there"], "name": "boundary b032", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": [["k", "v w"]], "input": ["k=v w"], "name": "boundary b033", "ok": true, "options": {}, "plain": false},
];

function build(c: Case): any {
  if (c.plain) return z.union([z.string(), z.array(z.string())]);
  const factory = (z as any)["keyValue"];
  expect(typeof factory).toBe("function");
  return factory();
}

for (const c of CASES) {
  test(c.name, () => {
    const result = build(c).safeParse(c.input);
    if (c.ok) {
      expect(result.success ? "success" : result.error.issues).toEqual("success");
      expect(result.data).toEqual(c.expected);
    } else {
      expect(result.success).toBe(false);
      expect(result.error.issues.map((i: any) => [i.code, i.message])).toEqual([c.expected]);
    }
  });
}
