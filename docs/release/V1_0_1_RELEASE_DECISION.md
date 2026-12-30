# ExecSurface 1.0.1 release decision

**RELEASE_V1_0_1_AUTHORIZED_BOUNDED** · 30 December 2026

AETHER X GLOBAL authorizes one stable patch for Linux x86_64 with native ptrace. Request revision 3 covers GitHub Release `v1.0.1`, eight publishable crates at exactly `1.0.1` and the `v1` Action channel. Authorization depends on successful qualification of the exact change set.

The [product merge](https://github.com/AETHERXGLOBAL/execsurface/pull/197) matched all 838 files of the reviewed head. Its 36 pull request jobs and 22 push jobs passed. The [evidence](https://github.com/AETHERXGLOBAL/execsurface/tree/97b8971fd0d3c25aaa3e4ed43d5755b931b4f58b/evidence/execsurface-1.0.1-20261230) includes failure history and reproduction commands. The arming change requires its own successful checks, separate internal review and exact-head merge.

The patch moves the exact registry install ahead of channel promotion so a registry failure leaves v1 consumers on the prior release. The immutable Action must prove PASS, REVIEW, BLOCK and ERROR before registry publication. Alpha prereleases retain their original order with registry publication after the moving-channel proof. No Alpha release is requested.

1. Verify the previous source, patch identity, protected tag policy, frozen compatibility contract, performance and regression checks. Stop on a mismatch.
2. Create the immutable version tag from the protected merge, attest the Linux archive and verify downloads, source installation and the immutable Action.
3. Publish in dependency order through the existing registry environment. Install the exact public version in a separate directory. Exercise controlled drift and the anonymous-file limitation.
4. Move only the classified channel with a lease on the previous tag object. Recheck Action decisions through the channel. Publish updated user guidance after verification.

If a stage fails, keep its record and resume only the failed and dependent work. Keep immutable history intact. Consumers can pin `v1.0.0` or install `execsurface` at `=1.0.0`. Any change to published bits requires a new release decision.

Anonymous-file identity remains incomplete. The CLI refuses to accept such an observation as a baseline. Independent external validation is not claimed.
