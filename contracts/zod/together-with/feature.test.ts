// Feature tests for together-with, generated from its IR by RepoForge (adapter zod).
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
  {"defaults": {}, "expected": {}, "input": {}, "name": "login_pair none_given c001", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": {"password": "alpha", "user": "alpha"}, "input": {"password": "alpha", "user": "alpha"}, "name": "login_pair all_given c002", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"user": "alpha"}, "name": "login_pair only_user c004", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"password": "alpha"}, "name": "login_pair all_but_user c005", "ok": false, "options": {}, "plain": false},
  {"defaults": {"user": "alpha"}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"password": "alpha"}, "name": "login_pair user_from_config c007", "ok": false, "options": {}, "plain": false},
  {"defaults": {"password": "alpha"}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"user": "alpha"}, "name": "login_pair password_from_config c010", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": {"host": "alpha", "port": "alpha"}, "input": {"host": "alpha", "port": "alpha"}, "name": "address_pair all_given c012", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'host' cannot be used without option 'port'."], "input": {"host": "alpha"}, "name": "address_pair only_host c014", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'port' cannot be used without option 'host'."], "input": {"port": "alpha"}, "name": "address_pair all_but_host c015", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha"}, "expected": ["custom", "Option 'port' cannot be used without option 'host'."], "input": {"port": "alpha"}, "name": "address_pair host_from_config c017", "ok": false, "options": {}, "plain": false},
  {"defaults": {"port": "alpha"}, "expected": ["custom", "Option 'host' cannot be used without option 'port'."], "input": {"host": "alpha"}, "name": "address_pair port_from_config c019", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": {"user": "alpha"}, "input": {"user": "alpha"}, "name": "guard login_pair without_keyword_only_user c021", "ok": true, "options": {}, "plain": true},
  {"defaults": {}, "expected": {"password": "alpha"}, "input": {"password": "alpha"}, "name": "guard login_pair without_keyword_all_but_user c022", "ok": true, "options": {}, "plain": true},
  {"defaults": {"user": "alpha"}, "expected": {"password": "alpha", "user": "alpha"}, "input": {"password": "alpha"}, "name": "guard login_pair without_keyword_user_from_config c023", "ok": true, "options": {}, "plain": true},
  {"defaults": {"user": "alpha"}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"host": "alpha", "password": "alpha", "port": "alpha"}, "name": "differential d000", "ok": false, "options": {}, "plain": false},
  {"defaults": {"password": "alpha", "port": "alpha"}, "expected": ["custom", "Option 'host' cannot be used without option 'port'."], "input": {"host": "alpha"}, "name": "differential d001", "ok": false, "options": {}, "plain": false},
  {"defaults": {"port": "alpha", "user": "alpha"}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"password": "alpha"}, "name": "differential d002", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'host' cannot be used without option 'port'."], "input": {"host": "alpha", "password": "alpha", "user": "alpha"}, "name": "differential d003", "ok": false, "options": {}, "plain": false},
  {"defaults": {"port": "alpha"}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"host": "alpha", "user": "alpha"}, "name": "differential d004", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"host": "alpha", "password": "alpha"}, "name": "differential d006", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": {"host": "alpha", "password": "alpha", "port": "alpha", "user": "alpha"}, "input": {"host": "alpha", "password": "alpha", "port": "alpha", "user": "alpha"}, "name": "differential d007", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"host": "alpha", "user": "alpha"}, "name": "differential d008", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha", "password": "alpha", "port": "alpha"}, "expected": {"host": "alpha", "password": "alpha", "port": "alpha"}, "input": {}, "name": "differential d010", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"host": "alpha", "password": "alpha", "port": "alpha"}, "name": "differential d011", "ok": false, "options": {}, "plain": false},
  {"defaults": {"port": "alpha"}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"host": "alpha", "password": "alpha"}, "name": "differential d013", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"host": "alpha", "port": "alpha", "user": "alpha"}, "name": "differential d014", "ok": false, "options": {}, "plain": false},
  {"defaults": {"password": "alpha"}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"host": "alpha", "port": "alpha", "user": "alpha"}, "name": "differential d015", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha"}, "expected": ["custom", "Option 'port' cannot be used without option 'host'."], "input": {"password": "alpha", "port": "alpha", "user": "alpha"}, "name": "differential d017", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha"}, "expected": {"host": "alpha", "password": "alpha", "user": "alpha"}, "input": {"password": "alpha", "user": "alpha"}, "name": "differential d020", "ok": true, "options": {}, "plain": false},
  {"defaults": {"password": "alpha"}, "expected": {"password": "alpha"}, "input": {}, "name": "differential d023", "ok": true, "options": {}, "plain": false},
  {"defaults": {"host": "alpha", "password": "alpha"}, "expected": ["custom", "Option 'port' cannot be used without option 'host'."], "input": {"port": "alpha"}, "name": "differential d024", "ok": false, "options": {}, "plain": false},
  {"defaults": {"user": "alpha"}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"host": "alpha", "password": "alpha"}, "name": "differential d025", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha", "password": "alpha"}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"port": "alpha", "user": "alpha"}, "name": "differential d026", "ok": false, "options": {}, "plain": false},
  {"defaults": {"port": "alpha"}, "expected": ["custom", "Option 'host' cannot be used without option 'port'."], "input": {"host": "alpha", "password": "alpha", "user": "alpha"}, "name": "differential d032", "ok": false, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"port": "alpha", "user": "alpha"}, "name": "differential d036", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha", "password": "alpha", "user": "alpha"}, "expected": ["custom", "Option 'port' cannot be used without option 'host'."], "input": {"port": "alpha"}, "name": "differential d040", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha", "port": "alpha", "user": "alpha"}, "expected": {"host": "alpha", "port": "alpha", "user": "alpha"}, "input": {}, "name": "differential d041", "ok": true, "options": {}, "plain": false},
  {"defaults": {"port": "alpha", "user": "alpha"}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"host": "alpha", "password": "alpha"}, "name": "differential d042", "ok": false, "options": {}, "plain": false},
  {"defaults": {"user": "alpha"}, "expected": ["custom", "Option 'host' cannot be used without option 'port'."], "input": {"host": "alpha"}, "name": "differential d046", "ok": false, "options": {}, "plain": false},
  {"defaults": {"port": "alpha"}, "expected": {"port": "alpha"}, "input": {}, "name": "differential d054", "ok": true, "options": {}, "plain": false},
  {"defaults": {"password": "alpha", "user": "alpha"}, "expected": {"host": "alpha", "password": "alpha", "port": "alpha", "user": "alpha"}, "input": {"host": "alpha", "port": "alpha"}, "name": "differential d055", "ok": true, "options": {}, "plain": false},
  {"defaults": {"host": "alpha", "password": "alpha", "port": "alpha"}, "expected": ["custom", "Option 'user' cannot be used without option 'password'."], "input": {"user": "alpha"}, "name": "differential d067", "ok": false, "options": {}, "plain": false},
  {"defaults": {"port": "alpha"}, "expected": {"password": "alpha", "port": "alpha", "user": "alpha"}, "input": {"password": "alpha", "user": "alpha"}, "name": "differential d070", "ok": true, "options": {}, "plain": false},
  {"defaults": {"password": "alpha"}, "expected": ["custom", "Option 'host' cannot be used without option 'port'."], "input": {"host": "alpha"}, "name": "differential d073", "ok": false, "options": {}, "plain": false},
  {"defaults": {"host": "alpha", "port": "alpha"}, "expected": {"host": "alpha", "password": "alpha", "port": "alpha", "user": "alpha"}, "input": {"password": "alpha", "user": "alpha"}, "name": "differential d076", "ok": true, "options": {}, "plain": false},
  {"defaults": {"user": "alpha"}, "expected": ["custom", "Option 'password' cannot be used without option 'user'."], "input": {"password": "alpha", "port": "alpha"}, "name": "differential d077", "ok": false, "options": {}, "plain": false},
];

function field(defaults: Record<string, string>, name: string) {
  const base = z.string();
  return name in defaults ? base.default(defaults[name] as string) : base.optional();
}

function build(c: Case): any {
  const plain: any = z.object({ "user": field(c.defaults, "user"), "password": field(c.defaults, "password"), "host": field(c.defaults, "host"), "port": field(c.defaults, "port") });
  if (c.plain) return plain;
  expect(typeof plain.requireTogether).toBe("function");
  return plain.requireTogether(...[["user", "password"], ["host", "port"]]);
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
