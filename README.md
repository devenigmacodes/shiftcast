# ShiftCast

ShiftCast forecasts the next day's hourly rental demand for Capital Bikeshare. The historical replay shows when predicted demand crosses a planning threshold, how uncertain the forecast is, and what actually happened. An optional local LLM prioritizes evidence for an operations brief.

## Run the project

From this directory, use Python 3.10 or later. The bundled dataset, forecasting code, benchmark, and dashboard work offline with the Python standard library.

```bash
python3 shiftcast.py report
open build/index.html
python3 shiftcast.py evaluate
python3 -m unittest -v
```

On other platforms, open `build/index.html` directly in a browser. Start with **October 2, 2012** and the **500 rentals/hour** threshold. The forecast flags four hours, with a peak of 815 at 17:00. Lower the threshold to see how the planning flags change. Expand **View hourly data** to inspect the forecast, baseline, interval, and actual count.

## Benchmark

| Measurement | Chronological holdout |
| --- | ---: |
| Observed hours | 2,168 across 92 days |
| Prior-week baseline MAE | 70.3 rentals/hour |
| Ridge regression MAE | 53.8 rentals/hour |
| Relative MAE reduction | 23.4% |
| Empirical interval coverage | 85.7% against a 90% target |
| Mean interval width | 197.1 rentals/hour |

The source file has 17,379 hourly records. Model fitting uses 13,586 observed hours before August 2012, interval calibration uses 1,464 observed hours in August–September, and testing uses October–December. Each test day's features may use observations from earlier test days, which simulates daily forecasting as new counts arrive. Weights and interval radii stay fixed throughout the test.

The forecasting model uses ridge regression with hour-by-workday indicators, calendar seasonality, elapsed time, the previous week's same-hour count, and same-hour summaries from prior days of the same workday type. The baseline repeats the previous week's same-hour count. When that hour is missing, both systems use the available historical same-hour median for the matching workday type, or zero if none exists. Every test day gets 24 forecasts. Missing observations remain missing and do not contribute to error or coverage. Actual future weather and same-day outcomes are excluded from features.

Intervals use the calibration absolute-error quantile within each six-hour band. The lower bound is clipped at zero. The holdout fell short of nominal coverage and has wide intervals. The data are sequential, so treat 90% as a calibration target and check empirical coverage. The threshold represents a what-if planning input. The source data are citywide counts from 2011–2012, so this replay cannot estimate station-level staffing needs or today's demand.

## Add a local LLM brief

Run Ollama with the model installed, then generate a brief in the terminal or embed the snapshot in the dashboard. [Ollama chat API documentation](https://docs.ollama.com/api/chat)

```bash
ollama pull qwen2.5:1.5b
python3 shiftcast.py brief 2012-10-02 --capacity 500 --model qwen2.5:1.5b --focus "Prioritize uncertainty"
python3 shiftcast.py report --date 2012-10-02 --capacity 500 --model qwen2.5:1.5b
```

Python computes the peak, threshold crossings, and interval facts. The LLM receives those facts and the operator's focus, then returns two or three evidence IDs in priority order. The renderer uses the original facts, so the model cannot insert unsupported counts. Unknown IDs, duplicate IDs, malformed responses, and service failures trigger a labeled rule-based fallback. The saved brief appears at its original date and threshold.

The benchmark evaluates the forecasting model and intervals. Tests exercise the LLM response contract with mocked responses. Live model output has yet to be evaluated.

## Résumé entry

**ShiftCast — Day-Ahead Demand Forecasting and LLM Briefing** · Python, time-series ML, Ollama, JavaScript

- Built a day-ahead demand forecasting pipeline on 17,379 public Capital Bikeshare records. Reduced hourly MAE by **23.4%** against a prior-week baseline across **2,168 observed hours** in a chronological holdout.
- Built an interactive demand replay with calibrated prediction intervals and integrated a local LLM that prioritizes validated evidence for operator briefs, with a rule-based fallback.

For an interview, explain how you prevented same-day leakage, why the baseline repeats the same hour a week earlier, and why you report measured coverage alongside MAE. Change the planning threshold during the demo and explain which decisions remain deterministic.

## Data attribution

The unmodified archive is from Hadi Fanaee-T (2013), *Bike Sharing*, UCI Machine Learning Repository, CC BY 4.0. The loader verifies the archive's SHA-256 and uses only `hour.csv`. See also Fanaee-T and Gama, *Event labeling combining ensemble detectors and background knowledge*. [Dataset](https://doi.org/10.24432/C5W894) · [License](https://creativecommons.org/licenses/by/4.0/) · [Paper](https://doi.org/10.1007/s13748-013-0040-3)
