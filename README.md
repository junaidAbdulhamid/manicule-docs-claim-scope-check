# Manicule-inspired Docs Claim Scope Check

A local preflight for developer documentation: does an attached snippet support the same capability, plan, and product release as the draft claim?

This independent portfolio prototype is inspired by [Manicule](https://manicule.com/) and its [Margin documentation framework](https://github.com/maniculehq/margin), which supports versioned content. Manicule already advertises a [beta Docs check](https://manicule.com/agent-visibility). This project makes no claim about what that check covers and does not integrate with Manicule or Margin.

## Try the fictional demo

Requires Python 3.8+ and the standard library. Uses no network, accounts, or external dependencies.

```bash
python3 audit.py demo.json
python3 -m unittest -v
```

A fictional PDF scheduler produces one `VERIFIED` claim (the Team plan cites matching Team help), one `SCOPE_MISMATCH` (Starter cites Team for an older release), and one `CONFLICT` (two Starter sources for the same release disagree). Expected demo exit: **1**.

The guide and release note can both mention PDF scheduling and still disagree. The checker records the reason per reference, so a reviewer knows whether to replace an inapplicable citation or resolve contradictory docs. When both an eligible reference and an out-of-scope one are attached, it returns `MIXED_SCOPE`; when a reference is absent it returns `MISSING_SOURCE` unless a same-scope contradiction takes precedence. Any review status exits 1; all verified exits 0; invalid input exits 2 with no result. Input is capped at 256 KiB.

## Scope and limitations

A reviewer supplies explicit normalized IDs, plan labels, exact releases, enabled booleans and source excerpts; see `demo.json`. Release and plan matching is exact: there is no version range inference or feature inheritance. The checker only compares supplied metadata and cited references; the label `VERIFIED` means those cited records agree with the input claim, not that the product actually behaves as stated or that the excerpt was faithfully tagged. It does not fetch pages, parse prose, choose citations, resolve authority, or claim to improve AI visibility.
