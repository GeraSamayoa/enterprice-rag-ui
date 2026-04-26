import os
from typing import Any

import requests
import streamlit as st
from dotenv import load_dotenv


load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api/v1")

st.set_page_config(
    page_title="Enterprise RAG Assistant",
    layout="wide",
)


st.markdown(
    """
<style>
[data-testid="stAppViewContainer"] {
    background:
        radial-gradient(circle at top left, rgba(37, 99, 235, 0.22), transparent 32%),
        radial-gradient(circle at top right, rgba(6, 182, 212, 0.16), transparent 28%),
        linear-gradient(135deg, #0f172a 0%, #111827 55%, #1e293b 100%);
    color: #f8fafc;
}

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #111827 0%, #1e293b 100%);
    color: white;
    border-right: 1px solid #334155;
}

.stButton>button {
    background: linear-gradient(90deg, #2563eb, #06b6d4);
    color: white;
    border-radius: 10px;
    border: none;
    font-weight: 700;
}

.stButton>button:hover {
    background: linear-gradient(90deg, #1d4ed8, #0891b2);
    color: white;
}

input, textarea, select {
    background-color: #0f172a !important;
    color: #f8fafc !important;
    border-radius: 8px !important;
}

input[type="password"]::-ms-reveal,
input[type="password"]::-ms-clear {
    display: none;
}

.login-card {
    margin-top: 8vh;
    background: rgba(15, 23, 42, 0.88);
    padding: 34px;
    border-radius: 22px;
    border: 1px solid #334155;
    box-shadow: 0 24px 60px rgba(0,0,0,0.35);
    backdrop-filter: blur(10px);
}

[data-testid="stMetric"] {
    background-color: #111827;
    padding: 8px 10px;
    border-radius: 12px;
    border: 1px solid #334155;
}

[data-testid="stMetric"] label {
    font-size: 12px !important;
}

[data-testid="stMetricValue"] {
    font-size: 18px !important;
}

[data-testid="stChatMessage"] {
    background-color: #111827;
    border-radius: 14px;
    border: 1px solid #334155;
}

div[data-testid="stExpander"] {
    background-color: #111827;
    border-radius: 12px;
    border: 1px solid #334155;
}

.rag-card {
    background-color: #111827;
    padding: 12px;
    border-radius: 14px;
    margin-bottom: 10px;
    border-left: 5px solid #2563eb;
    box-shadow: 0 8px 20px rgba(0,0,0,0.18);
}

.rag-title {
    color: #38bdf8;
    font-weight: 800;
    font-size: 15px;
}

.rag-muted {
    color: #cbd5e1;
    font-size: 12px;
}
</style>
""",
    unsafe_allow_html=True,
)


DEFAULT_FILTERS = {
    "departments": [
        "finance",
        "sales",
        "operations",
        "logistics",
        "inventory",
        "marketing",
    ],
    "periods": [
        "2025",
        "2026-03",
        "2026-04",
        "2026-05",
        "2026-Q1",
        "2026-Q2",
    ],
    "source_types": [
        "document",
        "db_record",
    ],
    "source_subtypes": [
        "txt",
        "pdf",
        "financial_report",
        "financial_analysis",
        "sales_report",
        "sales_analysis",
        "operations_report",
        "operations_analysis",
        "logistics_report",
        "logistics_analysis",
        "inventory_report",
        "inventory_analysis",
        "marketing_report",
        "marketing_analysis",
        "risk_report",
        "risk_analysis",
        "executive_report",
    ],
}


def init_state() -> None:
    defaults = {
        "access_token": None,
        "user_email": None,
        "session_id": None,
        "chat_history": [],
        "last_sources": [],
        "last_fragments": [],
        "last_retrieval": None,
        "last_latency_ms": None,
        "filter_options": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def api_headers(json: bool = True) -> dict[str, str]:
    headers = {}

    if json:
        headers["Content-Type"] = "application/json"

    if st.session_state.access_token:
        headers["Authorization"] = f"Bearer {st.session_state.access_token}"

    return headers


def extract_error_message(response: requests.Response) -> str:
    try:
        body = response.json()
    except Exception:
        return response.text

    if isinstance(body, dict):
        data = body.get("data")

        if isinstance(data, dict) and data.get("errors"):
            errors = data["errors"]
            readable = []

            for error in errors:
                loc = ".".join(str(part) for part in error.get("loc", []))
                msg = error.get("msg", "Validation error")
                readable.append(f"{loc}: {msg}")

            return " | ".join(readable)

        if body.get("detail"):
            return str(body["detail"])

        if body.get("message"):
            return str(body["message"])

    return str(body)


def post_json(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{API_BASE_URL}{path}"
    response = requests.post(url, json=payload, headers=api_headers(), timeout=180)

    if response.status_code >= 400:
        raise RuntimeError(extract_error_message(response))

    try:
        return response.json()
    except Exception:
        return {}


def get_json(path: str) -> dict[str, Any]:
    url = f"{API_BASE_URL}{path}"
    response = requests.get(url, headers=api_headers(), timeout=120)

    if response.status_code >= 400:
        raise RuntimeError(extract_error_message(response))

    try:
        return response.json()
    except Exception:
        return {}


def login(email: str, password: str) -> None:
    result = post_json(
        "/auth/login",
        {
            "email": email,
            "password": password,
        },
    )

    token = result.get("data", {}).get("access_token")

    if not token:
        raise RuntimeError("No se recibió access_token desde el backend.")

    st.session_state.access_token = token
    st.session_state.user_email = email


def register(full_name: str, email: str, password: str) -> None:
    result = post_json(
        "/auth/register",
        {
            "full_name": full_name,
            "email": email,
            "password": password,
        },
    )

    code = str(result.get("code"))

    if code not in {"200", "201"}:
        raise RuntimeError(result.get("message", "No fue posible crear el usuario."))


def logout() -> None:
    st.session_state.access_token = None
    st.session_state.user_email = None
    st.session_state.session_id = None
    st.session_state.chat_history = []
    st.session_state.last_sources = []
    st.session_state.last_fragments = []
    st.session_state.last_retrieval = None
    st.session_state.last_latency_ms = None
    st.session_state.filter_options = None


def render_login() -> None:
    col1, col2, col3 = st.columns([1.2, 1, 1.2])

    with col2:
        st.markdown('<div class="login-card">', unsafe_allow_html=True)

        st.title("Enterprise RAG")
        st.caption("Asistente documental empresarial con respuestas basadas en evidencia.")

        tab_login, tab_register = st.tabs(["Iniciar sesión", "Crear cuenta"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", key="login_email")
                password = st.text_input("Contraseña", type="password", key="login_password")
                submitted = st.form_submit_button("Entrar", use_container_width=True)

            if submitted:
                try:
                    login(email=email, password=password)
                    st.success("Sesión iniciada correctamente.")
                    st.rerun()
                except Exception as error:
                    st.error(str(error))

        with tab_register:
            with st.form("register_form"):
                full_name = st.text_input("Nombre completo", key="register_full_name")
                email = st.text_input("Email", key="register_email")
                password = st.text_input("Contraseña", type="password", key="register_password")
                submitted = st.form_submit_button("Crear cuenta", use_container_width=True)

            if submitted:
                try:
                    register(full_name=full_name, email=email, password=password)
                    st.success("Usuario creado correctamente. Ahora inicia sesión.")
                except Exception as error:
                    st.error(str(error))

        st.markdown("</div>", unsafe_allow_html=True)


def merge_filter_value(options: set[str], value: Any) -> None:
    if value is not None and str(value).strip():
        options.add(str(value).strip())


def load_filter_options() -> dict[str, list[str]]:
    if st.session_state.filter_options is not None:
        return st.session_state.filter_options

    departments = set(DEFAULT_FILTERS["departments"])
    periods = set(DEFAULT_FILTERS["periods"])
    source_types = set(DEFAULT_FILTERS["source_types"])
    source_subtypes = set(DEFAULT_FILTERS["source_subtypes"])

    try:
        result = get_json("/documents")
        data = result.get("data", {})
        documents = data.get("items", [])

        for doc in documents:
            merge_filter_value(source_types, doc.get("source_type"))
            merge_filter_value(source_subtypes, doc.get("source_subtype"))

            metadata = (
                doc.get("metadata_json")
                or doc.get("metadata")
                or doc.get("metadataJson")
                or {}
            )

            if isinstance(metadata, dict):
                merge_filter_value(departments, metadata.get("department"))
                merge_filter_value(periods, metadata.get("period"))

    except Exception:
        pass

    parsed = {
        "departments": sorted(departments),
        "periods": sorted(periods),
        "source_types": sorted(source_types),
        "source_subtypes": sorted(source_subtypes),
    }

    st.session_state.filter_options = parsed
    return parsed


def upload_document(file, chunk_size: int, chunk_overlap: int) -> dict[str, Any]:
    url = f"{API_BASE_URL}/ingestion/document"

    files = {
        "file": (
            file.name,
            file.getvalue(),
            file.type or "text/plain",
        )
    }

    params = {
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
    }

    response = requests.post(
        url,
        files=files,
        params=params,
        headers=api_headers(json=False),
        timeout=180,
    )

    if response.status_code >= 400:
        raise RuntimeError(extract_error_message(response))

    st.session_state.filter_options = None

    try:
        return response.json()
    except Exception:
        return {}


def index_embeddings(model_key: str = "primary") -> dict[str, Any]:
    url = f"{API_BASE_URL}/indexing/embeddings"
    params = {"model_key": model_key}

    response = requests.post(
        url,
        params=params,
        headers=api_headers(json=False),
        timeout=300,
    )

    if response.status_code >= 400:
        raise RuntimeError(extract_error_message(response))

    try:
        return response.json()
    except Exception:
        return {}


def build_answer_payload(question: str, settings: dict[str, Any]) -> dict[str, Any]:
    return {
        "question": question,
        "session_id": st.session_state.session_id,
        "top_k": settings["top_k"],
        "retrieval_mode": settings["retrieval_mode"],
        "embedding_model_key": settings["embedding_model_key"],
        "use_reranking": settings["use_reranking"],
        "rerank_top_n": settings["rerank_top_n"],
        "source_type_filter": settings["source_type_filter"] or None,
        "source_subtype_filter": settings["source_subtype_filter"] or None,
        "department_filter": settings["department_filter"] or None,
        "period_filter": settings["period_filter"] or None,
        "llm_provider": settings["llm_provider"],
        "llm_model": None,
        "temperature": settings["temperature"],
        "answer_mode": settings["answer_mode"],
        "use_memory": settings["use_memory"],
        "memory_limit": settings["memory_limit"],
    }


def ask_question(question: str, settings: dict[str, Any]) -> None:
    payload = build_answer_payload(question, settings)
    result = post_json("/query/answer", payload)
    data = result.get("data", {})

    st.session_state.session_id = data.get("session_id", st.session_state.session_id)

    answer = data.get("answer", "")

    st.session_state.chat_history.append({"role": "user", "content": question})
    st.session_state.chat_history.append({"role": "assistant", "content": answer})

    st.session_state.last_sources = data.get("sources", [])
    st.session_state.last_fragments = data.get("used_fragments", [])
    st.session_state.last_retrieval = data.get("retrieval")
    st.session_state.last_latency_ms = data.get("latency_ms")


def render_sidebar() -> dict[str, Any]:
    st.sidebar.title("Enterprise RAG")
    st.sidebar.caption("Configuración del asistente")

    st.sidebar.divider()

    retrieval_mode = st.sidebar.selectbox(
        "Modo retrieval",
        ["hybrid", "semantic", "keyword"],
        index=0,
    )

    embedding_model_key = st.sidebar.selectbox(
        "Modelo de embeddings",
        ["primary", "secondary"],
        index=0,
    )

    top_k = st.sidebar.slider("Top-k", min_value=1, max_value=10, value=3)
    use_reranking = st.sidebar.toggle("Usar reranking", value=True)
    rerank_top_n = st.sidebar.slider("Rerank top-n", min_value=1, max_value=20, value=6)

    st.sidebar.divider()
    st.sidebar.subheader("Filtros")

    filters = load_filter_options()

    department_filter = st.sidebar.selectbox(
        "Departamento",
        [""] + filters["departments"],
    )

    period_filter = st.sidebar.selectbox(
        "Periodo",
        [""] + filters["periods"],
    )

    source_type_filter = st.sidebar.selectbox(
        "Tipo de fuente",
        [""] + filters["source_types"],
    )

    source_subtype_filter = st.sidebar.selectbox(
        "Subtipo de fuente",
        [""] + filters["source_subtypes"],
    )

    if st.sidebar.button("Actualizar filtros", use_container_width=True):
        st.session_state.filter_options = None
        st.rerun()

    st.sidebar.divider()
    st.sidebar.subheader("LLM")

    llm_provider = st.sidebar.selectbox(
        "Proveedor",
        ["groq", "openrouter"],
        index=0,
    )

    temperature = st.sidebar.slider(
        "Temperature",
        min_value=0.0,
        max_value=1.0,
        value=0.1,
    )

    answer_mode = st.sidebar.selectbox(
        "Modo de respuesta",
        ["rag", "auto", "chat"],
        index=0,
    )

    st.sidebar.divider()
    st.sidebar.subheader("Memoria")

    use_memory = st.sidebar.toggle("Usar memoria corta", value=True)
    memory_limit = st.sidebar.slider("Mensajes recientes", min_value=0, max_value=20, value=6)

    st.sidebar.divider()

    st.sidebar.caption(f"Usuario: {st.session_state.user_email}")

    if st.sidebar.button("Cerrar sesión", use_container_width=True):
        logout()
        st.rerun()

    if st.sidebar.button("Reiniciar chat", use_container_width=True):
        st.session_state.chat_history = []
        st.session_state.session_id = None
        st.session_state.last_sources = []
        st.session_state.last_fragments = []
        st.session_state.last_retrieval = None
        st.session_state.last_latency_ms = None
        st.rerun()

    return {
        "retrieval_mode": retrieval_mode,
        "embedding_model_key": embedding_model_key,
        "top_k": top_k,
        "use_reranking": use_reranking,
        "rerank_top_n": rerank_top_n,
        "department_filter": department_filter,
        "period_filter": period_filter,
        "source_type_filter": source_type_filter,
        "source_subtype_filter": source_subtype_filter,
        "llm_provider": llm_provider,
        "temperature": temperature,
        "answer_mode": answer_mode,
        "use_memory": use_memory,
        "memory_limit": memory_limit,
    }


def render_sources() -> None:
    if not st.session_state.last_sources:
        st.info("Aún no hay fuentes. Haz una pregunta primero.")
        return

    for index, source in enumerate(st.session_state.last_sources, start=1):
        st.markdown(
            f"""
<div class="rag-card">
    <div class="rag-title">Fuente {index}: {source.get("document_title")}</div>
    <div class="rag-muted">Document ID: {source.get("document_id")}</div>
    <div class="rag-muted">Tipo: {source.get("source_type")} | Subtipo: {source.get("source_subtype")}</div>
</div>
""",
            unsafe_allow_html=True,
        )


def render_fragments() -> None:
    if not st.session_state.last_fragments:
        st.info("Aún no hay fragmentos recuperados.")
        return

    for index, fragment in enumerate(st.session_state.last_fragments, start=1):
        title = fragment.get("document_title", "Documento")
        score = (
            fragment.get("rerank_score")
            or fragment.get("similarity_score")
            or fragment.get("hybrid_score")
        )

        st.markdown(
            f"""
<div class="rag-card">
    <div class="rag-title">Fragmento {index}: {title}</div>
    <div class="rag-muted">Chunk ID: {fragment.get("chunk_id")} | Score: {score}</div>
</div>
""",
            unsafe_allow_html=True,
        )

        st.write(fragment.get("text"))

        metadata = fragment.get("metadata_json") or {}
        if metadata:
            st.json(metadata)

        st.divider()


def render_chat(settings: dict[str, Any]) -> None:
    st.title("Enterprise RAG Assistant")
    st.caption("Consulta reportes empresariales con respuestas basadas en evidencia.")

    with st.expander("Estado de configuración", expanded=False):
        cols = st.columns(3)
        cols[0].metric("Usuario", st.session_state.user_email or "-")
        cols[1].metric("Top-k", settings["top_k"])
        cols[2].metric("Latencia", f"{st.session_state.last_latency_ms or 0} ms")

    st.divider()

    left, right = st.columns([1.7, 0.9])

    with left:
        st.subheader("Chat")

        for message in st.session_state.chat_history:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        question = st.chat_input("Pregunta sobre los documentos empresariales...")

        if question:
            with st.spinner("Recuperando evidencia y generando respuesta..."):
                try:
                    ask_question(question, settings)
                    st.rerun()
                except Exception as error:
                    st.error(f"Error: {error}")

    with right:
        with st.expander("Fuentes usadas", expanded=False):
            render_sources()

        with st.expander("Fragmentos recuperados", expanded=False):
            render_fragments()

        with st.expander("Debug retrieval", expanded=False):
            if st.session_state.last_retrieval:
                st.json(st.session_state.last_retrieval)
            else:
                st.info("Sin información de retrieval todavía.")


def render_upload_tab() -> None:
    st.subheader("Carga de documentos")

    with st.form("upload_document_form"):
        file = st.file_uploader(
            "Selecciona un documento",
            type=["txt", "pdf"],
        )

        col1, col2 = st.columns(2)

        with col1:
            chunk_size = st.number_input(
                "Chunk size",
                min_value=100,
                max_value=2000,
                value=600,
                step=50,
            )

        with col2:
            chunk_overlap = st.number_input(
                "Chunk overlap",
                min_value=0,
                max_value=500,
                value=100,
                step=25,
            )

        auto_index = st.checkbox(
            "Indexar embeddings automáticamente",
            value=True,
        )

        embedding_model = st.selectbox(
            "Modelo para indexación",
            ["primary", "secondary"],
            index=0,
        )

        submitted = st.form_submit_button("Subir documento", use_container_width=True)

    if submitted:
        if file is None:
            st.warning("Selecciona un archivo.")
            return

        try:
            with st.spinner("Subiendo documento..."):
                result = upload_document(
                    file=file,
                    chunk_size=int(chunk_size),
                    chunk_overlap=int(chunk_overlap),
                )

            st.success("Documento subido correctamente.")
            st.json(result.get("data", result))

            if auto_index:
                with st.spinner("Indexando embeddings..."):
                    index_result = index_embeddings(model_key=embedding_model)

                st.success("Embeddings indexados correctamente.")
                st.json(index_result.get("data", index_result))

        except Exception as error:
            st.error(str(error))


def render_evaluation_tab() -> None:
    st.subheader("Evaluación")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Retrieval evaluation")

        if st.button("Correr evaluación retrieval", use_container_width=True):
            payload = {
                "top_k": 3,
                "retrieval_mode": "hybrid",
                "embedding_model_key": "primary",
                "use_reranking": True,
                "rerank_top_n": 6,
                "chunk_size_filter": None,
                "chunk_overlap_filter": None,
            }

            with st.spinner("Ejecutando evaluación..."):
                try:
                    result = post_json("/evaluation/retrieval/run", payload)
                    st.success("Evaluación completada.")
                    st.json(result.get("data", {}).get("summary", {}))
                except Exception as error:
                    st.error(str(error))

    with col2:
        st.markdown("### Answer evaluation")

        if st.button("Correr evaluación respuestas", use_container_width=True):
            payload = {
                "top_k": 3,
                "retrieval_mode": "hybrid",
                "embedding_model_key": "primary",
                "use_reranking": True,
                "rerank_top_n": 6,
                "llm_provider": "openrouter",
                "llm_model": None,
            }

            with st.spinner("Ejecutando evaluación de respuestas..."):
                try:
                    result = post_json("/evaluation/answers/run", payload)
                    st.success("Evaluación completada.")
                    st.json(result.get("data", {}).get("summary", {}))
                except Exception as error:
                    st.error(str(error))


def render_documents_tab() -> None:
    st.subheader("Biblioteca de documentos")

    if st.button("Cargar documentos", use_container_width=True):
        try:
            result = get_json("/documents")
            st.json(result.get("data", {}))
        except Exception as error:
            st.error(str(error))


def render_app() -> None:
    settings = render_sidebar()

    tab_chat, tab_upload, tab_eval, tab_docs = st.tabs(
        ["Chat RAG", "Carga", "Evaluación", "Biblioteca"]
    )

    with tab_chat:
        render_chat(settings)

    with tab_upload:
        render_upload_tab()

    with tab_eval:
        render_evaluation_tab()

    with tab_docs:
        render_documents_tab()


init_state()

if not st.session_state.access_token:
    st.session_state.chat_history = []
    render_login()
    st.stop()

render_app()