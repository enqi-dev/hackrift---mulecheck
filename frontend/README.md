# MuleCheck frontend (Streamlit)

```
cd frontend
pip install -r requirements.txt
streamlit run app.py
```

Runs on a **mock checker** by default. To use the real backend:

```
MULECHECK_API_URL=http://localhost:8000 streamlit run app.py
```

The backend must implement `POST /check`; the JSON contract is documented at the top of `api_client.py`.

Pages: Check an Ad, SafeJobs, Recruiter Simulator, Results (placeholder numbers), In too deep?
Mock parts to replace: `_mock_check` (backend), `SAMPLE_ADS` (Patrol output), `SCRIPT` in the simulator (Adaption model), numbers in Results.
