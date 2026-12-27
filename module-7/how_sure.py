"""What a perfect score on a few conversations tells you about the next thousand."""

import math

Z = 1.96  # for a 95% interval


def wilson(k, n):
    """95% Wilson interval (lower, upper) for a pass rate of k out of n."""
    # TODO: with p = k / n, compute
    #   denom  = 1 + Z^2 / n
    #   centre = p + Z^2 / (2n)
    #   margin = Z * sqrt(p * (1 - p) / n + Z^2 / (4n^2))
    #   and return (centre - margin) / denom, (centre + margin) / denom
    raise NotImplementedError("Module 7: implement wilson - see the lab")


def passes_needed(rate):
    """How many passes in a row it takes before an agent that is right only
    `rate` of the time would get that far less than 5% of the time."""
    # TODO: such an agent passes n times in a row with probability rate ** n.
    #   Return the smallest whole n for which that is below 0.05.
    raise NotImplementedError("Module 7: implement passes_needed - see the lab")


if __name__ == "__main__":
    for k, n, what in [(20, 20, "conversations"), (10, 10, "different situations")]:
        low, high = wilson(k, n)
        print(f"{k} of {n} {what}: 95% interval {low:.1%} to {high:.1%}")
    for rate in (0.90, 0.95, 0.99):
        print(f"to claim more than {rate:.0%}: {passes_needed(rate)} passes in a row")
