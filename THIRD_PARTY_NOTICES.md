# Third-party notices

This repository's training harness uses [PufferLib](https://github.com/PufferAI/PufferLib)
at commit `373723f10be77e175a879223d872bd92a57a8fc4`.

PufferLib is MIT licensed. Its `ocean/drone` environment was originally made
by Sam Turner and Finlay Sanders in 2025 and included in PufferLib under the
original project's MIT license. The upstream source retains the attribution:
<https://github.com/tensaur/drone>.

No PufferLib or drone simulator source is copied into this repository. The
container build checks out the pinned upstream revision, preserving its
license and notices.
