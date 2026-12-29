# FloorCast • presenter guide

Open FloorCast.html in a browser and use the arrows. Landscape works best. The HTML includes the screenshot, charts and recorded frames. The PDF keeps slide 6 at the shared pickup. The optional external Pages link requires internet and may show an older build.

## Six-minute talk

| Slides | Time | Speaker notes |
|---|---|---|
| 1–2 | 45 s | Ask where the audience would park a free elevator at 8 a.m. and at 5 p.m. Separate selecting a car, ordering stops and anticipating the next call. An unnecessary move can take the car away from a future pickup. |
| 3–4 | 55 s | Explain why every policy must receive identical calls. The generator knows future events while dispatch sees only released requests. The server advances virtual time. Browser frame rate cannot change the measured wait. |
| 5–6 | 70 s | Show both shafts. On slide 6 drag the slider to zero and press Play. Pause at the six-second pickup using the pickup button. E1 has three people and E2 has two. Continue to the end and check that all five exited. A recorded trace makes this step reproducible offline. |
| 7–8 | 55 s | Distinguish choosing a model, estimating its uncertainty and evaluating it. The weekly mean is strong on a repeating schedule. Ending the peak early in week seven makes it overpredict. Coverage measures how often the prediction interval includes the actual count. |
| 9–10 | 60 s | Describe the decision in milliseconds. The potential reduction in pickup delay must clear movement cost and a safety margin. The five-seed interval includes both harm and benefit. A small point estimate alone cannot justify rollout. |
| 11–12 | 75 s | The longer study uses different inputs. A conservative demand estimate can fall to zero. With no moves, the horizon experiment gives no evidence that moving improves service. Congestion also exposes a physical limit. Finish by describing the field records and paired service study needed before changing a controller. |

## Build and verify

From the repository root after setup, with Chromium installed, run the following.

```sh
bash scripts/build-pages.sh
node scripts/presentation.mjs
```

Outputs go to dist-presentation by default. Pass an output directory as the first argument to the Node script to change it. The script uses the existing Playwright dependency. It renders the built Pages app from local assets, waits for separated cabin labels and captures the dashboard. It checks the frame count, shared pickup, final exits, slide bounds, navigation, replay controls and offline loading. Inspect the exported PDF after chart or layout edits.

The source tables are in docs/EXPERIMENTS.md under corrections 5, 6 and 9. Their order and units matter. Recheck the accompanying text against those tables when results change. These are historical synthetic studies. The deck build does not rerun the experiments.
