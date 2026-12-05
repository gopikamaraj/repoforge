/-
`wrapeval`: the Lean model of `wrap_bulleted_list` as a program, for the cross-check against Python.

    lake exe wrapeval < inputs.json > outputs.json

stdin: a JSON list of `{"items": [text..], "width": n, "first": text, "rest": text}`; stdout: a JSON list of the
rendered texts, in the same order.
-/
import Lean.Data.Json
import RepoForgeIR.Ops.Wrap

open Lean RF

def txtOf (s : String) : Txt := s.toList.map Char.toNat
def strOf (t : Txt) : String := (t.map Char.ofNat).asString

def one (j : Json) : Except String Json := do
  let items ← (← j.getObjVal? "items").getArr?
  let items ← items.toList.mapM (fun x => txtOf <$> x.getStr?)
  let width ← (← j.getObjVal? "width").getNat?
  let first ← txtOf <$> (← j.getObjVal? "first").getStr?
  let rest ← txtOf <$> (← j.getObjVal? "rest").getStr?
  return Json.str (strOf (Wrap.render items width first rest))

def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let text ← stdin.readToEnd
  match Json.parse text >>= (·.getArr?) >>= (fun a => a.toList.mapM one) with
  | .ok outs => IO.println (Json.arr outs.toArray).compress; return 0
  | .error e => IO.eprintln e; return 1
