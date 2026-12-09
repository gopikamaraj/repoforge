def mutants(args):
    return [("swap-bounds", "the lower bound applies first", {"low": args["high"], "high": args["low"]}),
            ("widen-high", "the upper bound is inclusive", {"low": args["low"], "high": args["high"] + 1})]
