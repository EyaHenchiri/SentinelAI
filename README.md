# Python 3.11 recommended. Pinned for reproducibility across both machines.

# --- Machine learning ---
pandas==2.2.3
numpy==1.26.4
scikit-learn==1.5.2
xgboost==2.1.3
shap==0.46.0
matplotlib==3.9.3
joblib==1.4.2

# --- Backend ---
fastapi==0.115.6
uvicorn[standard]==0.32.1
pydantic==2.10.3
python-multipart==0.0.20
fpdf2==2.8.3           # PDF export (backend/export.py)

# --- Frontend ---
streamlit==1.41.1
pyarrow==18.1.0        # newer pyarrow needs NumPy 2
plotly==5.24.1
requests==2.32.3

# --- Testing ---
pytest==8.3.4
httpx==0.28.1
