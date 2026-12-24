<a href="https://cameronaaron.com">
  <picture>
    <source media="(max-width: 600px) and (prefers-reduced-motion: reduce)" srcset="assets/hero-phone-still.svg">
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/hero-still.svg">
    <source media="(max-width: 600px)" srcset="assets/hero-phone.svg">
    <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
    <img src="assets/hero-light.svg" width="100%" alt="Cameron Aaron, M.Ed., Los Angeles. EMT, CNA, software engineer, security researcher and future nurse practitioner. Below the name, a heart monitor draws one beat for each of the 36 pull requests merged into 17 other people's projects; taller beats changed more lines.">
  </picture>
</a>

I'm an EMT, a CNA and a software engineer in Los Angeles. I build privacy and security tools, mostly in Rust, and send fixes to the open source I use. I'm applying to entry-level MSN programs for 2027, on the way to becoming a psychiatric-mental health nurse practitioner.

[Website](https://cameronaaron.com) · [Credentials](https://cameronaaron.com/credentials) · [LinkedIn](https://www.linkedin.com/in/kamisama) · [Music](https://open.spotify.com/artist/0CpLZvas7C2hpxSKkqQL7M) · [Email](mailto:cameronthescientist@pm.me)

## Things I've made

| Project | What it is |
| :-- | :-- |
| **[Tantalum](https://github.com/cameronaaron/Tantalum)** | A hardened Chromium browser for macOS, ported from Trivalent. An early test build, not endorsed by the projects it builds on. |
| **[novachannel](https://github.com/cameronaaron/novachannel)** | Post-quantum messaging in Rust that also tries to hide who is talking to whom. Unaudited research code. |
| **[The Room Remembers You](https://github.com/cameronaaron/the-room-remembers-you)** | An offline gallery installation that remembers where people walked and never keeps a camera frame. |
| **[Firewatch](https://github.com/cameronaaron/firewatch)** | Watches the places you care about for wildfire and rates each one from SAFE to EVACUATE. |
| **[Homestead](https://github.com/cameronaaron/homestead-core)** | One Rust service that runs a community farm: plantings, harvests, animals, volunteers and the farm stand. |
| **[It Was The Dog](https://github.com/cameronaaron/it-was-the-dog)** | A multiplayer 3D physics game. You're a cat, home alone, with two minutes to wreck the place and blame the dog. |

## Fixes in other people's projects

<a href="https://github.com/rwdavies/STITCH/pull/122">
  <picture>
    <source media="(max-width: 600px) and (prefers-reduced-motion: reduce)" srcset="assets/stitch-phone-still.svg">
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/stitch-still.svg">
    <source media="(max-width: 600px)" srcset="assets/stitch-phone.svg">
    <source media="(prefers-color-scheme: dark)" srcset="assets/stitch-dark.svg">
    <img src="assets/stitch-light.svg" width="100%" alt="Two bars compare reading times. STITCH took 31.97 seconds to read an 80,000-site reference panel before my pull request and 0.35 seconds after it, 92 times faster.">
  </picture>
</a>

- **Genomics:** made [STITCH](https://github.com/rwdavies/STITCH/pull/122) read reference panels in linear time, corrected flipped allele frequencies in [ADAMIXTURE](https://github.com/AI-sandbox/ADAMIXTURE/pull/16), and added protein and nucleotide output to [orphos](https://github.com/FullHuman/orphos/pull/19).
- **GrapheneOS:** a [satellite connection notice](https://github.com/GrapheneOS/Messaging/pull/487) in the messaging app and a fix for a [call log crash](https://github.com/GrapheneOS/platform_packages_apps_Dialer/pull/75).
- **uutils:** [for-in loops](https://github.com/uutils/awk/pull/240), [range patterns](https://github.com/uutils/awk/pull/236) and more in the Rust rewrite of awk, plus work on [coreutils](https://github.com/uutils/coreutils/pull/17536) and [tar](https://github.com/uutils/tar/pull/481).
- **Developer tools:** a [`--compress` mode](https://github.com/mufeedvh/code2prompt/pull/364) for code2prompt that cut one large codebase's prompt by 83%, and an [input method fix](https://github.com/zed-industries/gpui/pull/988) for GPUI on Windows.

> This is a complicated feature; I'm surprised we had the tools to implement this in so few lines.
>
> [@Alonely0](https://github.com/uutils/awk/pull/240#pullrequestreview-6387612929), reviewing for-in loops in uutils awk

> This is a nice PR with clear changes. We missed this default quadratic behaviour of Rcpp vectors.
>
> [@Zilong-Li](https://github.com/rwdavies/STITCH/pull/122#issuecomment-7799015914), on the STITCH fix

## Come and play

<a href="https://cameronaaron.com/capstone"><picture><source media="(prefers-reduced-motion: reduce)" srcset="assets/card-capstone-still.svg"><img src="assets/card-capstone.svg" width="400" alt="Bridging Transitions, a five-part educational video series. Explore the capstone."></picture></a>
<a href="https://cameronaaron.com/#research-playground"><picture><source media="(prefers-reduced-motion: reduce)" srcset="assets/card-playground-still.svg"><img src="assets/card-playground.svg" width="400" alt="Follow your curiosity: interactive companions to the research. Enter the playground."></picture></a>

<sub>The heartbeats are real: [every pull request behind them](scripts/merged.json), as of December 24, 2026, drawn by [one script](scripts/build.py).</sub>
