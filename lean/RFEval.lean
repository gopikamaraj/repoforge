/-
`rfeval`: the Lean interpreter as a program, for the cross-check against the Python interpreter.

    lake exe rfeval <task> [plain]  < inputs.json  > outcomes.json

stdin: a JSON list of inputs `{"argv": [..], "env": [[k, v]..], "config": [[i, val]..], "defaults": [[i, val]..]}`
where a value is `{"one": scalar}` or `{"many": [scalar..]}` and a scalar is `null`, a boolean, an integer,
`{"str": text}` or `{"kv": [key, value]}`. stdout: one outcome per input, in the same encoding
(`{"ok": {"vals": .., "srcs": ..}}`, `{"err": {..}}` or `"unsupported"`).
-/
import Lean.Data.Json
import RepoForgeIR.Registry
import RepoForgeIR.V19Registry

open Lean RF

def txtOf (s : String) : Txt := s.toList.map Char.toNat
def strOf (t : Txt) : String := (t.map Char.ofNat).asString

def scalarOf (j : Json) : Except String Scalar :=
  match j with
  | .null => pure .none
  | .bool b => pure (.bool b)
  | .num n =>
    if n.exponent = 0 then pure (.int n.mantissa) else throw s!"not an integer: {j}"
  | _ => do
    match j.getObjVal? "str" with
    | .ok s => return .str (txtOf (← s.getStr?))
    | .error _ =>
      let kv ← j.getObjVal? "kv"
      let a ← kv.getArr?
      if h : a.size = 2 then return .kv (txtOf (← a[0].getStr?)) (txtOf (← a[1].getStr?))
      else throw "kv needs two texts"

def valOf (j : Json) : Except String Val := do
  match j.getObjVal? "one" with
  | .ok s => return .one (← scalarOf s)
  | .error _ =>
    let xs ← (← j.getObjVal? "many").getArr?
    return .many (← xs.toList.mapM scalarOf)

def pairList {α β : Type} (j : Json) (f : Json → Except String α) (g : Json → Except String β) :
    Except String (List (α × β)) := do
  let xs ← j.getArr?
  xs.toList.mapM fun x => do
    let a ← x.getArr?
    if h : a.size = 2 then return (← f a[0], ← g a[1]) else throw "a pair needs two items"

def field (j : Json) (k : String) : Json := (j.getObjVal? k).toOption.getD (Json.arr #[])

def inputOf (j : Json) : Except String Input := do
  let argv ← (field j "argv").getArr?
  return {
    argv := (← argv.toList.mapM (fun a => a.getStr?)).map txtOf,
    env := ← pairList (field j "env") (fun a => txtOf <$> a.getStr?) (fun a => txtOf <$> a.getStr?),
    config := ← pairList (field j "config") (fun a => a.getNat?) valOf,
    defaults := ← pairList (field j "defaults") (fun a => a.getNat?) valOf,
    -- v1.9 E1: the nested default map as leaves `[[key..], val]` (absent: none)
    cfgTree := ← pairList (field j "cfgTree")
      (fun a => do let ks ← a.getArr?; return (← ks.toList.mapM (fun k => k.getStr?)).map txtOf) valOf }

def scalarJson : Scalar → Json
  | .none => .null
  | .bool b => .bool b
  | .int i => toJson i
  | .str s => Json.mkObj [("str", .str (strOf s))]
  | .kv k v => Json.mkObj [("kv", .arr #[.str (strOf k), .str (strOf v)])]

def valJson : Val → Json
  | .one s => Json.mkObj [("one", scalarJson s)]
  | .many xs => Json.mkObj [("many", .arr (xs.map scalarJson).toArray)]

def srcJson : Source → Json
  | .cli => "cli" | .env => "env" | .config => "config" | .dflt => "default"

def argJson : Arg → Json
  | .opts p => Json.mkObj [("opts", toJson p)]
  | .nat n => Json.mkObj [("nat", toJson n)]
  | .repr v => Json.mkObj [("repr", valJson v)]
  | .str v => Json.mkObj [("str", valJson v)]
  | .reprs xs => Json.mkObj [("reprs", .arr (xs.map (fun x => Json.str (strOf x))).toArray)]
  | .strs xs => Json.mkObj [("strs", .arr (xs.map (fun x => Json.str (strOf x))).toArray)]
  | .envvar e => Json.mkObj [("envvar", match e with | some t => .str (strOf t) | none => .null)]

def outcomeJson : Outcome → Json
  | .ok vals srcs => Json.mkObj [("ok", Json.mkObj [("vals", .arr (vals.map valJson).toArray),
                                                     ("srcs", .arr (srcs.map srcJson).toArray)])]
  | .err e => Json.mkObj [("err", Json.mkObj [
      ("cls", match e.cls with | .usage => "usage" | .badParameter => "bad_parameter"),
      ("exit", toJson e.exit), ("tmpl", toJson e.tmpl),
      ("args", .arr (e.args.map (fun (a, x) => Json.arr #[.str (strOf a), argJson x])).toArray),
      ("op", toJson e.op), ("param", match e.param with | some p => toJson p | none => .null)])]
  | .unsupported => "unsupported"

def main (args : List String) : IO UInt32 := do
  let some task := args.head? | IO.eprintln "usage: rfeval <task> [plain]" *> return 2
  let plain := args.drop 1 == ["plain"]
  let some (spec, plainSpec) := lookup? task (registry ++ v19registry) | IO.eprintln s!"unknown task {task}" *> return 2
  let stdin ← IO.getStdin
  let text ← stdin.readToEnd
  match Json.parse text >>= fun j => j.getArr? >>= fun xs => xs.toList.mapM inputOf with
  | .error e => IO.eprintln s!"bad input: {e}" *> return 2
  | .ok inputs =>
    let s := if plain then plainSpec else spec
    let outs := inputs.map (fun i => outcomeJson (eval s i))
    IO.println (Json.arr outs.toArray).compress
    return 0
