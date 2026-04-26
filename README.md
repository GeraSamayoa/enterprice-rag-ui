# Enterprise RAG UI

Frontend en Streamlit para consumir la API del proyecto Enterprise RAG.

## Requisitos

- Python 3.11+
- Backend corriendo en `http://127.0.0.1:8000`

## Instalación

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Variables de entorno

Crear `.env`:

```env
API_BASE_URL=http://127.0.0.1:8000/api/v1
```

## Ejecutar

```bash
streamlit run app.py
```
