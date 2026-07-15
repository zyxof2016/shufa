"""
Shufa Web UI - Streamlit Interface

Run: streamlit run webapp.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
from PIL import Image

from shufa import (
    ImagePreprocessor,
    CharacterExtractor,
    CharacterDatabase,
    CopybookGenerator,
    CHARACTERS_DIR,
    COPYBOOKS_DIR,
    SOURCE_IMAGES_DIR,
)
from shufa.config import COPYBOOK_PRESETS, COPYBOOK_SETTINGS
from shufa.data_source import SyntheticRubbingGenerator


st.set_page_config(page_title="Shufa - Calligraphy Copybook Generator",
                   page_icon="📜", layout="wide")

# ============================================================
# Sidebar
# ============================================================
st.sidebar.title("Shufa")
st.sidebar.markdown("Calligraphy Copybook Generator")

page = st.sidebar.radio("Navigation", [
    "Generate Copybook",
    "Extract Characters",
    "Batch Process",
    "Database",
])

# ============================================================
# Page: Generate Copybook
# ============================================================
if page == "Generate Copybook":
    st.header("Generate Calligraphy Copybook")

    col1, col2 = st.columns([1, 1])

    with col1:
        st.subheader("Settings")

        text_input = st.text_input("Characters to practice",
                                   value="永和九年", help="Enter characters")

        preset = st.selectbox("Preset", ["custom"] + list(COPYBOOK_PRESETS.keys()))

        mode = st.radio("Mode", ["trace", "copy", "blank"],
                       format_func=lambda x: {"trace": "Trace (red overlay)",
                                              "copy": "Copy (full display)",
                                              "blank": "Blank practice"}[x])

        grid_type = st.selectbox("Grid type", ["tian", "mi", "hui", "none"],
                                format_func=lambda x: {
                                    "tian": "Tian-zi-ge (cross)",
                                    "mi": "Mi-zi-ge (cross + diagonal)",
                                    "hui": "Hui-zi-ge (nested box)",
                                    "none": "No guide lines"}[x])

        repeat = st.slider("Repeats per character", 1, 10, 4)

    with col2:
        st.subheader("Custom Parameters")

        grid_size = st.slider("Grid size (pt)", 40, 150, 80)
        cols = st.slider("Columns", 2, 10, 5)
        rows = st.slider("Rows per page", 4, 12, 8)
        opacity = st.slider("Trace opacity", 0.05, 1.0, 0.25, 0.05)

    # Build settings
    settings = {
        "grid_size": grid_size,
        "cols_per_row": cols,
        "rows_per_page": rows,
        "trace_opacity": opacity,
    }

    effective_preset = preset if preset != "custom" else None

    if st.button("Generate Copybook", type="primary"):
        with st.spinner("Generating..."):
            generator = CopybookGenerator(preset=effective_preset, settings=settings)

            # Use synthetic images as demo data
            synth_dir = CHARACTERS_DIR / "synthetic"
            if not synth_dir.exists():
                gen = SyntheticRubbingGenerator()
                gen.create_single_char_images(20, output_dir=str(synth_dir))

            img_paths = sorted(synth_dir.glob("*.png"))
            img_paths = [str(p) for p in img_paths[:len(text_input) * repeat]]

            # Repeat for each character
            repeated = []
            for p in img_paths:
                repeated.append(p)

            output_path = COPYBOOKS_DIR / "web_generated.pdf"
            output_path.parent.mkdir(parents=True, exist_ok=True)

            generator.generate_from_images(
                image_paths=repeated,
                output_path=str(output_path),
                title=f"Shufa - {text_input}",
                grid_type=grid_type if grid_type != "tian" else None,
                mode=mode,
            )

        st.success(f"Copybook generated!")

        with open(str(output_path), "rb") as f:
            st.download_button("Download PDF", f, file_name="copybook.pdf",
                              mime="application/pdf")

    # Show preview of extracted characters
    st.subheader("Character Preview")
    synth_dir = CHARACTERS_DIR / "synthetic"
    if synth_dir.exists():
        imgs = sorted(synth_dir.glob("*.png"))[:10]
        cols_p = st.columns(5)
        for i, img_path in enumerate(imgs):
            col = cols_p[i % 5]
            col.image(str(img_path), width=80)


# ============================================================
# Page: Extract Characters
# ============================================================
elif page == "Extract Characters":
    st.header("Extract Characters from Stele Image")

    uploaded = st.file_uploader("Upload stele rubbing image",
                               type=["png", "jpg", "jpeg", "bmp"])

    col1, col2 = st.columns(2)
    with col1:
        method = st.selectbox("Extraction method",
                             ["projection", "contours", "grid"])
        is_rubbing = st.checkbox("Is rubbing (dark bg, white text)", True)
        grid_rows = st.number_input("Grid rows", 1, 50, 4)
        grid_cols = st.number_input("Grid cols", 1, 50, 5)

    if uploaded is not None:
        # Save uploaded file
        temp_path = SOURCE_IMAGES_DIR / f"upload_{uploaded.name}"
        with open(str(temp_path), "wb") as f:
            f.write(uploaded.getbuffer())

        with col1:
            if st.button("Extract Characters", type="primary"):
                with st.spinner("Extracting..."):
                    extractor = CharacterExtractor()
                    extract_dir = CHARACTERS_DIR / "web_extracted"
                    extract_dir.mkdir(parents=True, exist_ok=True)

                    method_kw = {}
                    if method == "grid":
                        method_kw = {"grid_rows": grid_rows, "grid_cols": grid_cols}

                    chars = extractor.extract_all_characters(
                        str(temp_path), method=method,
                        output_dir=str(extract_dir),
                        is_rubbing=is_rubbing,
                        **method_kw,
                    )

                st.success(f"Extracted {len(chars)} characters!")

                # Show results
                with col2:
                    st.subheader("Extracted Characters")
                    char_paths = sorted(extract_dir.glob("*.png"))
                    n_cols = min(5, len(char_paths))
                    if n_cols > 0:
                        grid = st.columns(n_cols)
                        for i, p in enumerate(char_paths):
                            grid[i % n_cols].image(str(p), width=80)


# ============================================================
# Page: Batch Process
# ============================================================
elif page == "Batch Process":
    st.header("Batch Process Stele Images")

    st.markdown("""
    Upload multiple stele rubbing images to batch-extract characters.
    """)

    uploaded_files = st.file_uploader("Upload images",
                                      type=["png", "jpg", "jpeg", "bmp"],
                                      accept_multiple_files=True)

    style = st.selectbox("Calligraphy style",
                        ["ou_ti", "yan_ti", "liu_ti", "zhao_ti", "wang_xizhi"])

    method = st.selectbox("Extraction method", ["projection", "contours", "grid"])

    if uploaded_files and st.button("Batch Process", type="primary"):
        extractor = CharacterExtractor()
        total_chars = 0

        progress = st.progress(0)
        for i, uf in enumerate(uploaded_files):
            temp_path = SOURCE_IMAGES_DIR / f"batch_{uf.name}"
            with open(str(temp_path), "wb") as f:
                f.write(uf.getbuffer())

            extract_dir = CHARACTERS_DIR / f"batch_{i:03d}"
            extract_dir.mkdir(parents=True, exist_ok=True)

            try:
                chars = extractor.extract_all_characters(
                    str(temp_path), method=method,
                    output_dir=str(extract_dir), is_rubbing=True
                )
                total_chars += len(chars)
            except Exception as e:
                st.warning(f"Failed: {uf.name}: {e}")

            progress.progress((i + 1) / len(uploaded_files))

        st.success(f"Batch complete! Extracted {total_chars} characters total.")


# ============================================================
# Page: Database
# ============================================================
elif page == "Database":
    st.header("Character Database")

    db = CharacterDatabase()
    db.init_default_styles()

    stats = db.get_statistics()
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Images", stats["total_images"])
    col2.metric("Unique Characters", stats["unique_characters"])

    st.subheader("Styles")
    styles = db.get_all_styles()
    for s in styles:
        count = stats["style_statistics"].get(s["name"], 0)
        st.markdown(f"**{s['name']}** ({s['author']}, {s['era']}) - {count} chars")
