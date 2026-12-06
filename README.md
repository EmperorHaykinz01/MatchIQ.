# MatchIQ – Smart Sports Prediction Engine

A starter web dashboard for organizing football and basketball fixtures, recording predictions, and tracking outcomes.

## Current capabilities
- Streamlit dashboard
- CSV fixture preview/import workflow
- Manual prediction log
- Outcome tracking (pending, win, loss, void)
- Basic descriptive hit-rate reporting

## Important limitations
This is a foundation, not a trained prediction model. It does not currently fetch live fixtures, odds, injuries, lineups, or statistics. It does not generate betting recommendations. Do not treat manually entered values as verified data.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy
1. Upload this project to a GitHub repository.
2. Sign in to Streamlit Community Cloud using GitHub.
3. Create an app and select `app.py` as the main file.

## Next development steps
1. Add verified football fixture/results data.
2. Add basketball fixture/results data.
3. Build separate football and basketball statistical models.
4. Backtest using time-ordered historical data.
5. Add odds comparison, probability calibration, and value filters.
6. Add automated daily scanning only after data quality is validated.
