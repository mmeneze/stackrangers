# StackRangers website

Run `npm ci` followed by `npm run dev` from this directory. Run `npm run build`
to produce the static site in `website/dist`.

In the repository's **Settings → Pages**, select **GitHub Actions** as the
deployment source. The website workflow validates pull requests and publishes
from `main`. If Pages is enabled after merging, run the **StackRangers website**
workflow manually. Its public URL comes from the Pages deployment.

The website build uses relative asset paths. It works at the project URL
`https://mmeneze.github.io/stackrangers/` and at the root of a custom domain.

## Analytics

`analytics.js` loads Google Analytics 4 only on `stackrangers.mnzailabs.com`, with the
same rules as mnzailabs.com: no Google signals, no ads personalization, cookies limited to
180 days, a notice with immediate opt-out in most regions, and prior consent for European
time zones, UTC-style zones and unknown ones. A `?ref=<channel>` link becomes the GA4 session
source (`utm_*` parameters win when present). Run `npm test` to check these rules.
