"""The step debugger's core: flows as ordered steps over a checkpointed state, run in batch or one step at a time.

* :mod:`repoforge.stepper.core`: ``Step``, ``StepResult``, ``Flow``, ``Engine`` (batch and interactive runs).
* :mod:`repoforge.stepper.store`: a session on disk (``.repoforge/sessions/<sid>/``): state by content hash,
  one checkpoint manifest per executed step, events written with the trace library.
* :mod:`repoforge.stepper.gate`: the model gate every model call in a session goes through.
* :mod:`repoforge.stepper.session`: the controller the UI drives (step, run to, re-run, edit, fork, cancel).
* :mod:`repoforge.stepper.flows`: the two flows, ``spec_compiled`` and ``localflow``.

This package must stay importable from ``repoforge.drafting.chain`` without import cycles: keep this file empty of
imports.
"""
