// Feature tests for trim-value-min-size-value-regex, generated from its IR by RepoForge (adapter zod).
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
  {"defaults": {}, "expected": "alpha", "input": "alpha", "name": "token_src cli_only c001", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "beta", "input": "beta", "name": "token_src env_only c002", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "gamma", "input": "gamma", "name": "token_src config_only c003", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "delta", "input": "delta", "name": "token_src default_only c004", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "padded", "input": "  padded  ", "name": "token_strip padded c011", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "ab", "name": "token_length_min min_2_chars c012", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "abc", "name": "token_length_min min_3_chars c013", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abcd", "input": "abcd", "name": "token_length_min min_4_chars c014", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "  qq  ", "name": "token_length_min min_padded_2_chars c015", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "!!!", "name": "token_pattern mismatch c017", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "ab", "input": "ab", "name": "guard token_length_min without_keyword_min_2_chars c018", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": true},
  {"defaults": {}, "expected": "  qq  ", "input": "  qq  ", "name": "guard token_length_min without_keyword_min_padded_2_chars c019", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": true},
  {"defaults": {}, "expected": "  padded  ", "input": "  padded  ", "name": "guard token_strip without_keyword_padded c021", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": true},
  {"defaults": {}, "expected": ["too_small", "got 0 characters or items, but at least 3 are required."], "input": "", "name": "boundary b001", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 0 characters or items, but at least 3 are required."], "input": " ", "name": "boundary b002", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 1 characters or items, but at least 3 are required."], "input": "a", "name": "boundary b003", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc123", "input": "abc123", "name": "boundary b007", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "  abc  ", "name": "boundary b008", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "\tab\n", "name": "boundary b009", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 1 characters or items, but at least 3 are required."], "input": "   a   ", "name": "boundary b010", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 0 characters or items, but at least 3 are required."], "input": "  ", "name": "boundary b011", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "ABC", "name": "boundary b012", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "Abc", "name": "boundary b013", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "abc!", "name": "boundary b014", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "ab c", "name": "boundary b015", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": " abc!", "name": "boundary b016", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "a_c", "name": "boundary b017", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "123", "input": "123", "name": "boundary b018", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "12", "name": "boundary b019", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "\u00e9\u00e9\u00e9", "name": "boundary b020", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "\u00a0abc\u00a0", "name": "boundary b021", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "abc\u2003", "name": "boundary b022", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "\ud83d\ude00\ud83d\ude00", "name": "boundary b023", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "\ud83d\ude00\ud83d\ude00\ud83d\ude00", "name": "boundary b024", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "it's", "name": "boundary b025", "ok": false, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "input": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "name": "boundary b026", "ok": true, "options": {"minSize": 3, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 0 characters or items, but at least 3 are required."], "input": "", "name": "boundary b027", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "ab", "name": "boundary b028", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc123", "input": "abc123", "name": "boundary b029", "ok": true, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "   a   ", "name": "boundary b030", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "Abc", "name": "boundary b031", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": " abc!", "name": "boundary b032", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "12", "name": "boundary b033", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "abc\u2003", "name": "boundary b034", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "it's", "name": "boundary b035", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "  abc  ", "name": "boundary b036", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "30s", "input": "30s", "name": "boundary b038", "ok": true, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "1h", "name": "boundary b039", "ok": false, "options": {"minSize": 3, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "", "name": "boundary b040", "ok": false, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "ab", "input": "ab", "name": "boundary b041", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc123", "input": "abc123", "name": "boundary b042", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "a", "input": "   a   ", "name": "boundary b043", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "Abc", "name": "boundary b044", "ok": false, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": " abc!", "name": "boundary b045", "ok": false, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "12", "input": "12", "name": "boundary b046", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "abc\u2003", "name": "boundary b047", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "it's", "name": "boundary b048", "ok": false, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "  abc  ", "name": "boundary b049", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "30s", "input": "30s", "name": "boundary b051", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "1h", "input": "1h", "name": "boundary b052", "ok": true, "options": {"trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 0 characters or items, but at least 3 are required."], "input": "", "name": "boundary b053", "ok": false, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "ab", "name": "boundary b054", "ok": false, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "abc123", "input": "abc123", "name": "boundary b055", "ok": true, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 1 characters or items, but at least 3 are required."], "input": "   a   ", "name": "boundary b056", "ok": false, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "Abc", "input": "Abc", "name": "boundary b057", "ok": true, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "abc!", "input": " abc!", "name": "boundary b058", "ok": true, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "12", "name": "boundary b059", "ok": false, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "abc\u2003", "name": "boundary b060", "ok": true, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "it's", "input": "it's", "name": "boundary b061", "ok": true, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "  abc  ", "name": "boundary b062", "ok": true, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "30s", "input": "30s", "name": "boundary b064", "ok": true, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 3 are required."], "input": "1h", "name": "boundary b065", "ok": false, "options": {"minSize": 3, "trimValue": true}, "plain": false},
  {"defaults": {}, "expected": "", "input": "", "name": "boundary b066", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "ab", "input": "ab", "name": "boundary b067", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "abc123", "input": "abc123", "name": "boundary b068", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "   a   ", "input": "   a   ", "name": "boundary b069", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "Abc", "input": "Abc", "name": "boundary b070", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": " abc!", "input": " abc!", "name": "boundary b071", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "12", "input": "12", "name": "boundary b072", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "abc\u2003", "input": "abc\u2003", "name": "boundary b073", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "it's", "input": "it's", "name": "boundary b074", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "  abc  ", "input": "  abc  ", "name": "boundary b075", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "30s", "input": "30s", "name": "boundary b077", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": "1h", "input": "1h", "name": "boundary b078", "ok": true, "options": {}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 0 characters or items, but at least 1 are required."], "input": "", "name": "boundary b079", "ok": false, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "ab", "input": "ab", "name": "boundary b080", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc123", "input": "abc123", "name": "boundary b081", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "a", "input": "   a   ", "name": "boundary b082", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "Abc", "name": "boundary b083", "ok": false, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": " abc!", "name": "boundary b084", "ok": false, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "12", "input": "12", "name": "boundary b085", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "abc\u2003", "name": "boundary b086", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["invalid_format", "the value does not match the required pattern."], "input": "it's", "name": "boundary b087", "ok": false, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc", "input": "  abc  ", "name": "boundary b088", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "30s", "input": "30s", "name": "boundary b090", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "1h", "input": "1h", "name": "boundary b091", "ok": true, "options": {"minSize": 1, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 0 characters or items, but at least 5 are required."], "input": "", "name": "boundary b092", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 5 are required."], "input": "ab", "name": "boundary b093", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": "abc123", "input": "abc123", "name": "boundary b094", "ok": true, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 1 characters or items, but at least 5 are required."], "input": "   a   ", "name": "boundary b095", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 3 characters or items, but at least 5 are required."], "input": "Abc", "name": "boundary b096", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 4 characters or items, but at least 5 are required."], "input": " abc!", "name": "boundary b097", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 5 are required."], "input": "12", "name": "boundary b098", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 3 characters or items, but at least 5 are required."], "input": "abc\u2003", "name": "boundary b099", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 4 characters or items, but at least 5 are required."], "input": "it's", "name": "boundary b100", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 3 characters or items, but at least 5 are required."], "input": "  abc  ", "name": "boundary b101", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 3 characters or items, but at least 5 are required."], "input": "30s", "name": "boundary b103", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
  {"defaults": {}, "expected": ["too_small", "got 2 characters or items, but at least 5 are required."], "input": "1h", "name": "boundary b104", "ok": false, "options": {"minSize": 5, "trimValue": true, "valueRegex": "[a-z0-9]+"}, "plain": false},
];

function build(c: Case): any {
  const plain: any = z.string();
  if (c.plain) return plain;
  expect(typeof plain.sanitize).toBe("function");
  return plain.sanitize(c.options);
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
