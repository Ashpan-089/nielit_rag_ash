import base64

import streamlit as st
import streamlit.components.v1 as components

from memory.memory_manager import MemoryManager
from services.tts_service import TextToSpeechService
from utils.file_utils import move_to_processed, save_uploaded_file


st.set_page_config(
    page_title="NIELIT AI Assistant",
    layout="wide",
)


@st.cache_resource(show_spinner=False)
def get_controller():
    from controllers.chat_controller import ChatController

    return ChatController()


@st.cache_resource(show_spinner=False)
def get_upload_pipeline():
    from ingestion.upload_ingestion import UploadIngestionPipeline

    return UploadIngestionPipeline()


@st.cache_resource(show_spinner=False)
def get_static_pipeline():
    from ingestion.static_ingestion import StaticIngestionPipeline

    return StaticIngestionPipeline()


def play_answer_audio(answer_text):
    try:
        tts_service = TextToSpeechService()
        audio_path = tts_service.synthesize(
            answer_text,
            output_path="output/assistant_reply.mp3",
        )

        with open(audio_path, "rb") as audio_file:
            audio_bytes = audio_file.read()

        encoded_audio = base64.b64encode(audio_bytes).decode("utf-8")
        html = f"""
        <audio autoplay controls style="display:none;">
            <source src="data:audio/mp3;base64,{encoded_audio}" type="audio/mpeg">
        </audio>
        """
        components.html(html, height=0)
    except Exception as exc:
        st.caption(f"Audio playback unavailable: {exc}")


def main():
    if "access_mode" not in st.session_state:
        st.session_state.access_mode = None
    if "admin_email" not in st.session_state:
        st.session_state.admin_email = ""

    if st.session_state.access_mode is None:
        st.title("NIELIT AI Assistant")
        st.write("Choose how you want to continue.")

        selected_role = st.radio(
            "I am a",
            options=["User", "Admin"],
            horizontal=True,
            key="role_selection",
        )

        if selected_role == "Admin":
            email = st.text_input(
                "Admin email",
                value=st.session_state.admin_email,
                placeholder="Enter your email",
            )
        else:
            email = ""

        if st.button("Continue", use_container_width=True):
            if selected_role == "Admin" and not email.strip():
                st.warning("Please enter your email to continue as admin.")
            else:
                st.session_state.access_mode = selected_role.lower()
                st.session_state.admin_email = email.strip()
                st.rerun()

        st.stop()

    is_admin = st.session_state.access_mode == "admin"
    is_authorized_admin = (
        is_admin
        and st.session_state.admin_email.strip().lower()
        == "ashpanbijrounta4938@gmail.com"
    )

    st.title("NIELIT AI Assistant")

    controller = None
    upload_pipeline = None
    static_pipeline = None
    backend_error = None

    try:
        controller = get_controller()
        upload_pipeline = get_upload_pipeline()
        static_pipeline = get_static_pipeline()
    except Exception as exc:
        backend_error = exc

    with st.sidebar:
        if is_admin:
            st.header("Admin Tools")

            if not is_authorized_admin:
                st.warning(
                    "Access denied. Only the authorized admin can upload and index documents."
                )
            else:
                if backend_error:
                    st.error(f"Backend unavailable: {backend_error}")
                    st.caption(
                        "Install the missing dependencies and confirm your "
                        "vector store / model configuration."
                    )
                else:
                    st.success("Backend ready")

                uploaded_pdf = st.file_uploader(
                    "Upload a PDF for instant indexing",
                    type=["pdf"],
                    disabled=upload_pipeline is None,
                )

                if st.button(
                    "Index Uploaded PDF",
                    use_container_width=True,
                    disabled=upload_pipeline is None,
                ):
                    if uploaded_pdf is None:
                        st.warning("Choose a PDF before indexing.")
                    else:
                        with st.spinner("Saving and indexing PDF..."):
                            saved_file = save_uploaded_file(uploaded_pdf)
                            processed_document = upload_pipeline.ingest_file(
                                str(saved_file)
                            )
                            move_to_processed(saved_file)

                        st.success(
                            f"Indexed {processed_document.name} "
                            f"with {len(processed_document.chunks)} chunks."
                        )

                if st.button(
                    "Build Static Knowledge Base",
                    use_container_width=True,
                    disabled=static_pipeline is None,
                ):
                    with st.spinner("Indexing static knowledge base..."):
                        processed_documents = static_pipeline.ingest_directory()

                    if processed_documents:
                        st.success(
                            f"Indexed {len(processed_documents)} static document(s)."
                        )
                    else:
                        st.info("No supported static documents were found to index.")
        else:
            st.header("User View")
            st.info("You are using the regular user experience.")

    chat_messages = MemoryManager.get_chat_messages()

    for message in chat_messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    if backend_error:
        st.info(
            "The UI is up, but the MVP backend is not ready yet. "
            "See the sidebar error for the missing piece."
        )
        return

    question = st.chat_input("Ask your question...")

    if not question:
        return

    history = MemoryManager.get_history()
    MemoryManager.add_user_message(question)

    with st.chat_message("user"):
        st.write(question)

    response = controller.stream_ask(
        question=question,
        history=history,
    )

    with st.chat_message("assistant"):
        answer = st.write_stream(response["stream"])

        if answer:
            play_answer_audio(answer)

    MemoryManager.add_assistant_message(
        content=answer,
        sources=response["sources"],
    )
  

if __name__ == "__main__":
    main()
  #ashpanbijrounta4938@gmail.com 
