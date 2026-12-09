def evaluate(args, value):
    if args["low"] > args["high"]:
        raise ValueError("low is above high")
    return max(args["low"], min(args["high"], value))
